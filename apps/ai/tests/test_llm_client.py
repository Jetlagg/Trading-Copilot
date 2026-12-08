from types import SimpleNamespace

import pytest

from copilot_ai.llm import client, secrets

FAKE_KEY = "test-key-not-real"


def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setattr(client, "gemini_api_key", lambda: FAKE_KEY)
    monkeypatch.setenv("LLM_MODELS", "gemini/primary, gemini/backup")


def test_uses_first_model(monkeypatch):
    calls = []

    def fake_completion(**kwargs):
        calls.append(kwargs)
        return _resp(" คำอธิบาย ")

    monkeypatch.setattr(client.litellm, "completion", fake_completion)
    result = client.complete("system", "user")

    assert result == client.LlmResult(text="คำอธิบาย", model="gemini/primary")
    assert calls[0]["api_key"] == FAKE_KEY
    assert calls[0]["messages"][0] == {"role": "system", "content": "system"}


def test_falls_back_when_primary_fails(monkeypatch):
    def fake_completion(model, **kwargs):
        if model == "gemini/primary":
            raise RuntimeError("rate limited")
        return _resp("จากรุ่นสำรอง")

    monkeypatch.setattr(client.litellm, "completion", fake_completion)
    assert client.complete("s", "u").model == "gemini/backup"


def test_error_log_does_not_contain_details(monkeypatch, caplog):
    def fake_completion(model, **kwargs):
        raise RuntimeError(f"https://example.invalid/?key={FAKE_KEY}")

    monkeypatch.setattr(client.litellm, "completion", fake_completion)
    with pytest.raises(client.LlmUnavailableError):
        client.complete("s", "u")
    assert FAKE_KEY not in caplog.text


def test_error_log_redacts_google_style_key(monkeypatch, caplog):
    leaked = "AIza" + "x" * 35  # รูปแบบเดียวกับ key ของ Google แต่ไม่ใช่ key จริง

    def fake_completion(model, **kwargs):
        raise RuntimeError(f"bad request ?key={leaked} status=400")

    monkeypatch.setattr(client.litellm, "completion", fake_completion)
    with pytest.raises(client.LlmUnavailableError):
        client.complete("s", "u")
    assert leaked not in caplog.text
    assert "status=400" in caplog.text  # ยังเห็นสาเหตุไว้แก้ปัญหา


def test_no_temperature_sent(monkeypatch):
    # Gemini 3.x ไม่รับ temperature ถ้าส่งไปจะ error ทุกครั้ง
    calls = []
    monkeypatch.setattr(client.litellm, "completion", lambda **kw: calls.append(kw) or _resp("ok"))
    client.complete("s", "u")
    assert "temperature" not in calls[0]


def test_empty_response_tries_next(monkeypatch):
    responses = iter([_resp(""), _resp("ok")])
    monkeypatch.setattr(client.litellm, "completion", lambda **kw: next(responses))
    assert client.complete("s", "u").model == "gemini/backup"


def test_default_models(monkeypatch):
    monkeypatch.delenv("LLM_MODELS")
    assert client.configured_models()[0] == "gemini/gemini-3.5-flash-lite"


# ---------- secrets ----------


@pytest.fixture
def clean_secrets(monkeypatch):
    secrets.gemini_api_key.cache_clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY_PARAM", raising=False)
    yield
    secrets.gemini_api_key.cache_clear()


def test_key_from_env(monkeypatch, clean_secrets):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    assert secrets.gemini_api_key() == FAKE_KEY


def test_missing_key_error_has_no_value(clean_secrets):
    with pytest.raises(secrets.MissingApiKeyError):
        secrets.gemini_api_key()
