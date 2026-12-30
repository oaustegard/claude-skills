"""Regression tests; every API call is mocked, no network."""
import sys
import threading
from pathlib import Path

import pytest

pytest.importorskip("anthropic")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import claude_client as cc
import orchestration as orch
from agent_pool import AgentPool
from task_state import TaskTracker


@pytest.fixture
def api(monkeypatch):
    """Replace invoke_claude; records (prompt, kwargs), echoes the last user text."""
    calls = []

    def fake(prompt, **kw):
        calls.append((prompt, kw))
        if prompt == "boom":
            raise cc.ClaudeInvocationError("bad request", status_code=400)
        if not prompt and not kw.get("messages"):
            raise ValueError("Prompt cannot be empty")
        return "ok"

    monkeypatch.setattr(cc, "invoke_claude", fake)
    monkeypatch.setattr(orch, "invoke_claude", fake)
    monkeypatch.setattr(orch.time, "sleep", lambda s: None)
    return calls


def test_spawn_creates_agent(api):
    pool = AgentPool(shared_system="team")
    pool.spawn("sécurité", system="focus")
    assert pool.agents() == ["sécurité"]
    assert pool.run("sécurité", "go") == "ok"


def test_reserve_commits_on_success_and_rolls_back_on_error(api):
    pool = AgentPool()
    with pool.reserve("analyst") as res:
        res.configure(system="s")
    assert "analyst" in pool
    with pytest.raises(RuntimeError):
        with pool.reserve("other"):
            raise RuntimeError
    assert "other" not in pool
    pool.spawn("other")


def test_spawn_limits(api):
    pool = AgentPool(max_depth=2, max_agents=2)
    pool.spawn("a")
    with pytest.raises(ValueError):
        pool.spawn("a")
    pool.spawn("b", parent="a")
    with pytest.raises(ValueError):
        pool.spawn("c")
    pool.max_agents = 5
    with pytest.raises(ValueError):
        pool.spawn("c", parent="b")


def test_failed_turn_keeps_history_and_mail(monkeypatch):
    def fail(prompt, **kw):
        raise cc.ClaudeInvocationError("down", status_code=529)

    monkeypatch.setattr(cc, "invoke_claude", fail)
    pool = AgentPool()
    with pool.reserve("a"):
        pass
    pool._agents.setdefault("a", cc.ConversationThread())
    pool.send("b", to="a", content="finding")
    with pytest.raises(cc.ClaudeInvocationError):
        pool.run("a", "go")
    assert pool._agents["a"].messages == []
    assert [m.content for m in pool._mailbox] == ["finding"]


@pytest.mark.parametrize("retries", [1, 3])
def test_managed_makes_max_retries_retries(monkeypatch, retries):
    for fn in (orch.invoke_parallel_managed, orch.invoke_parallel_with_reconciliation):
        calls = []

        def fail(prompt, **kw):
            calls.append(1)
            raise cc.ClaudeInvocationError("overloaded", status_code=529)

        monkeypatch.setattr(orch, "invoke_claude", fail)
        monkeypatch.setattr(orch.time, "sleep", lambda s: None)
        assert fn([{"prompt": "x"}], max_retries=retries) == [None]
        assert len(calls) == retries + 1


def test_bad_item_does_not_abort_managed_batch(api):
    for fn in (orch.invoke_parallel_managed, orch.invoke_parallel_with_reconciliation):
        assert fn([{"prompt": ""}, {"prompt": "hi"}]) == [None, "ok"]


def test_tracker_stops_after_max_retries():
    t = TaskTracker(max_retries=0)
    t.add("x")
    t.claim("x")
    t.start("x")
    t.fail("x")
    with pytest.raises(RuntimeError):
        t.retry("x")


@pytest.mark.parametrize("name", ["invoke_parallel_streaming", "invoke_parallel_interruptible"])
def test_shared_system_and_per_prompt_settings(monkeypatch, api, name):
    seen = []
    monkeypatch.setattr(cc, "invoke_claude_streaming", lambda prompt, **kw: seen.append(kw) or "ok")
    getattr(cc, name)([{"prompt": "p", "system": "mine", "model": "claude-haiku-5-5", "max_tokens": 7}],
                      shared_system="SHARED")
    kw = seen[0] if seen else api[0][1]
    assert [b["text"] for b in kw["system"]] == ["SHARED", "mine"]
    assert (kw["model"], kw["max_tokens"]) == ("claude-haiku-5-5", 7)


def test_interrupt_keeps_completed_results(monkeypatch):
    token = cc.InterruptToken()
    started = threading.Barrier(2)

    def fake(prompt, **kw):
        started.wait(timeout=5)
        token.interrupt()
        return prompt

    monkeypatch.setattr(cc, "invoke_claude", fake)
    out = cc.invoke_parallel_interruptible(
        [{"prompt": "a"}, {"prompt": "b"}, {"prompt": "c"}], interrupt_token=token, max_workers=2)
    assert out == ["a", "b", None]


@pytest.mark.parametrize("fn", [orch.invoke_parallel_with_reconciliation, orch.invoke_parallel_managed])
@pytest.mark.parametrize("ids", [True, False])
def test_reconcile_may_return_modified_copies(api, fn, ids):
    prompts = [{"prompt": p, **({"task_id": p} if ids else {})} for p in ("a", "b", "c")]

    def reconcile(ps, tracker):
        return [{**p, "max_tokens": 7} for p in ps if p["prompt"] != "b"]

    assert fn(prompts, reconcile=reconcile) == ["ok", None, "ok"]
    assert sorted(p for p, _ in api) == ["a", "c"]
    assert all(kw["max_tokens"] == 7 for _, kw in api)


@pytest.mark.parametrize("fn", [orch.invoke_parallel_with_reconciliation, orch.invoke_parallel_managed])
def test_reconcile_unmatchable_dict_raises(api, fn):
    with pytest.raises(ValueError, match="task_id"):
        fn([{"prompt": "a"}], reconcile=lambda ps, t: [{"prompt": "rewritten"}])
