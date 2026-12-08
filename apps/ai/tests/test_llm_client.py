import pytest
import requests

from copilot_ai.llm import client, secrets

FAKE_KEY = "test-key-not-real"


class FakeResponse:
    def __init__(self, text=None, status=200, body=""):
        self.status_code = status
        self.ok = status < 400
        self.text = body
        self._text = text

    def json(self):
        return {"choices": [{"message": {"content": self._text}}]}


def _ok(text):
    return FakeResponse(text=text)


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setattr(client, "api_key", lambda provider: FAKE_KEY)
    monkeypatch.setenv("LLM_MODELS", "gemini/primary, gemini/backup")


def _post(monkeypatch, fn):
    monkeypatch.setattr(client.requests, "post", fn)


def test_uses_first_model(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _ok(" คำอธิบาย ")

    _post(monkeypatch, fake_post)
    result = client.complete("system", "user")

    assert result == client.LlmResult(text="คำอธิบาย", model="gemini/primary")
    url, kwargs = calls[0]
    assert url == f"{client.PROVIDERS['gemini']}/chat/completions"
    assert kwargs["json"]["model"] == "primary"
    assert kwargs["json"]["messages"][0] == {"role": "system", "content": "system"}


def test_key_sent_in_header_not_url(monkeypatch):
    calls = []
    _post(monkeypatch, lambda url, **kw: calls.append((url, kw)) or _ok("ok"))
    client.complete("s", "u")

    url, kwargs = calls[0]
    assert FAKE_KEY not in url
    assert kwargs["headers"] == {"Authorization": f"Bearer {FAKE_KEY}"}


def test_falls_back_when_primary_fails(monkeypatch):
    def fake_post(url, json, **kwargs):
        if json["model"] == "primary":
            raise requests.ConnectionError("connection reset")
        return _ok("จากรุ่นสำรอง")

    _post(monkeypatch, fake_post)
    assert client.complete("s", "u").model == "gemini/backup"


@pytest.mark.parametrize("status", [429, 503])
def test_http_error_falls_back(monkeypatch, status):
    responses = iter([FakeResponse(status=status, body="quota"), _ok("ok")])
    _post(monkeypatch, lambda url, **kw: next(responses))
    assert client.complete("s", "u").model == "gemini/backup"


def test_error_log_does_not_contain_key(monkeypatch, caplog):
    def fake_post(url, **kwargs):
        raise requests.HTTPError(f"https://example.invalid/?key={FAKE_KEY}")

    _post(monkeypatch, fake_post)
    with pytest.raises(client.LlmUnavailableError):
        client.complete("s", "u")
    assert FAKE_KEY not in caplog.text


def test_error_log_redacts_google_style_key(monkeypatch, caplog):
    leaked = "AIza" + "x" * 35  # รูปแบบเดียวกับ key ของ Google แต่ไม่ใช่ key จริง
    _post(monkeypatch, lambda url, **kw: FakeResponse(status=400, body=f"bad key {leaked}"))
    with pytest.raises(client.LlmUnavailableError):
        client.complete("s", "u")
    assert leaked not in caplog.text
    assert "HTTP 400" in caplog.text  # ยังเห็นสาเหตุไว้แก้ปัญหา


def test_no_temperature_sent(monkeypatch):
    # Gemini 3.x ไม่รับ temperature ถ้าส่งไปจะ error ทุกครั้ง
    calls = []
    _post(monkeypatch, lambda url, **kw: calls.append(kw) or _ok("ok"))
    client.complete("s", "u")
    assert "temperature" not in calls[0]["json"]


def test_empty_response_tries_next(monkeypatch):
    responses = iter([_ok(""), _ok("ok")])
    _post(monkeypatch, lambda url, **kw: next(responses))
    assert client.complete("s", "u").model == "gemini/backup"


def test_unknown_provider_is_skipped(monkeypatch):
    monkeypatch.setenv("LLM_MODELS", "nope/model, gemini/backup")
    _post(monkeypatch, lambda url, **kw: _ok("ok"))
    assert client.complete("s", "u").model == "gemini/backup"


def test_skips_backup_when_budget_used_up(monkeypatch):
    # รุ่นแรกค้างจนเกือบหมดเวลา ต้องไม่ลองรุ่นสำรอง (กันเกิน 30 วินาทีของ API Gateway)
    clock = [100.0]
    monkeypatch.setattr(client.time, "monotonic", lambda: clock[0])
    calls = []

    def slow_fail(url, **kwargs):
        calls.append(kwargs)
        clock[0] += client.TOTAL_BUDGET_SECONDS - 1
        raise requests.Timeout("timeout")

    _post(monkeypatch, slow_fail)
    with pytest.raises(client.LlmUnavailableError):
        client.complete("s", "u")
    assert len(calls) == 1


def test_backup_gets_only_remaining_time(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(client.time, "monotonic", lambda: clock[0])
    timeouts = []

    def fake_post(url, json, timeout, **kwargs):
        timeouts.append(timeout)
        if json["model"] == "primary":
            clock[0] += 12
            raise requests.Timeout("timeout")
        return _ok("ok")

    _post(monkeypatch, fake_post)
    assert client.complete("s", "u").model == "gemini/backup"
    assert timeouts == [client.TIMEOUT_SECONDS, client.TOTAL_BUDGET_SECONDS - 12]


def test_default_models(monkeypatch):
    monkeypatch.delenv("LLM_MODELS")
    assert client.configured_models()[0] == "gemini/gemini-3.5-flash-lite"


# ---------- secrets ----------


@pytest.fixture
def clean_secrets(monkeypatch):
    secrets.api_key.cache_clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY_PARAM", raising=False)
    yield
    secrets.api_key.cache_clear()


def test_key_from_env(monkeypatch, clean_secrets):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    assert secrets.api_key("gemini") == FAKE_KEY


def test_missing_key_error_has_no_value(clean_secrets):
    with pytest.raises(secrets.MissingApiKeyError, match="GEMINI_API_KEY"):
        secrets.api_key("gemini")
