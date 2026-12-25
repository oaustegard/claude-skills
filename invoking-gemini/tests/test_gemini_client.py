"""Offline tests for gemini_client: every HTTP call is mocked."""
import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gemini_client as gc  # noqa: E402

CF = {"CF_ACCOUNT_ID": "acct", "CF_GATEWAY_ID": "gw", "CF_API_TOKEN": "fake-token"}


class Resp:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self.payload, self.text = status, payload, text

    def json(self):
        return self.payload

    def raise_for_status(self):
        pass


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for k in ("CF_ACCOUNT_ID", "CF_GATEWAY_ID", "CF_API_TOKEN", "GOOGLE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(gc.time, "sleep", lambda s: None)
    monkeypatch.setattr(gc, "get_cf_credentials", lambda: dict(CF))


def test_schema_keeps_fields_named_like_schema_keywords():
    pydantic = pytest.importorskip("pydantic")

    class Book(pydantic.BaseModel):
        title: str
        default: int
        examples: list[str]

    class Shelf(pydantic.BaseModel):
        books: list[Book]

    for schema in (gc._pydantic_to_schema(Book),
                   gc._pydantic_to_schema(Shelf)["properties"]["books"]["items"]):
        assert set(schema["properties"]) == {"title", "default", "examples"}
        assert "title" not in schema["properties"]["title"]  # keyword still stripped


def test_rate_limit_is_retried(monkeypatch):
    ok = {"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}
    replies = [Resp(429, text="RESOURCE_EXHAUSTED"), Resp(200, ok)]
    monkeypatch.setattr(gc.requests, "post", lambda *a, **k: replies.pop(0))
    assert gc.invoke_gemini("x") == "hi"


def test_api_key_not_in_url_or_error_output(monkeypatch, capsys):
    monkeypatch.setattr(gc, "get_cf_credentials",
                        lambda: {**CF, "GOOGLE_API_KEY": "SECRETKEY"})
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen["headers"] = headers
        raise gc.requests.ConnectionError(f"cannot connect to {url}")

    monkeypatch.setattr(gc.requests, "post", post)
    assert gc.invoke_gemini("x") is None
    assert "SECRETKEY" not in capsys.readouterr().out
    assert seen["headers"]["x-goog-api-key"] == "SECRETKEY"


def test_speech_creates_output_directory(monkeypatch, tmp_path):
    audio = base64.b64encode(b"\0" * 48044).decode()
    monkeypatch.setattr(gc, "_rest_request", lambda *a, **k: {
        "steps": [{"content": [{"type": "audio", "data": audio}]}]})
    out = tmp_path / "new dir" / "línea.wav"
    assert gc.generate_speech("Huginn", output_path=str(out))["seconds"] == 1.0
    assert out.exists()
