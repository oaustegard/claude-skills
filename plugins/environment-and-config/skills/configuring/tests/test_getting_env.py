import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from configuring import get_env, load_env  # noqa: E402
from configuring.scripts import getting_env  # noqa: E402


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    getting_env._cache.clear()
    yield
    getting_env._cache.clear()


def test_load_env_first_does_not_hide_other_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("CFG_FROM_OS", "os")
    (tmp_path / "my file.env").write_text("CFG_FROM_FILE=é\n", encoding="utf-8")
    load_env(tmp_path / "my file.env")
    assert get_env("CFG_FROM_FILE") == "é"
    assert get_env("CFG_FROM_OS") == "os"


@pytest.mark.parametrize("value", ["c2VjcmV0MQ=", "c2VjcmV0MTI=="])
def test_single_value_file_keeps_base64_padding(tmp_path, value):
    f = tmp_path / "turso-token.txt"
    f.write_text(value + "\n")
    assert load_env(f) == {"TURSO_TOKEN": value}


def test_single_value_file_key_value_form(tmp_path):
    f = tmp_path / "turso-token.txt"
    f.write_text("OTHER=abc=\n")
    assert load_env(f) == {"OTHER": "abc="}
