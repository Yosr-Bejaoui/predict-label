import json
import urllib.error

import pytest

from app import llm


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def text_payload(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def http_error(code, body):
    return urllib.error.HTTPError(
        url="https://generativelanguage.googleapis.com/test",
        code=code,
        msg="mock HTTP error",
        hdrs=None,
        fp=MockHttpBody(body),
    )


class MockHttpBody:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body.encode("utf-8")

    def close(self):
        pass


def test_missing_key_returns_safe_llm_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(llm.LLMError, match="GEMINI_API_KEY"):
        llm.complete_text("system", "user")


def test_empty_answer_is_llm_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["test-model"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", ())
    monkeypatch.setattr(
        llm.urllib.request,
        "urlopen",
        lambda req, timeout: FakeResponse({"candidates": [{"content": {"parts": []}}]}),
    )

    with pytest.raises(llm.LLMError, match="empty response"):
        llm.complete_text("system", "user")


def test_429_then_success_retries_and_returns_text(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["test-model"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", (0,))
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    attempts = []

    def fake_urlopen(req, timeout):
        attempts.append(req)
        if len(attempts) == 1:
            raise http_error(429, "quota exceeded")
        return FakeResponse(text_payload("retried answer"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    assert llm.complete_text("system", "user") == "retried answer"
    assert len(attempts) == 2


@pytest.mark.parametrize("status", (500, 503))
def test_500_503_every_attempt_redacts_key_and_url(monkeypatch, status):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["test-model"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", (0,))
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    def fake_urlopen(req, timeout):
        raise http_error(status, "secret-test-key https://generativelanguage.googleapis.com")

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(llm.LLMError) as exc_info:
        llm.complete_text("system", "user")

    message = str(exc_info.value)
    assert "secret-test-key" not in message
    assert "https://generativelanguage.googleapis.com" not in message


def test_200_without_text_parts_is_unexpected_response(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["test-model"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", ())

    monkeypatch.setattr(
        llm.urllib.request,
        "urlopen",
        lambda req, timeout: FakeResponse({"candidates": [{"content": {"parts": [{}]}}]}),
    )

    with pytest.raises(llm.LLMError, match="unexpected response"):
        llm.complete_text("system", "user")


def test_429_on_every_attempt_every_model_never_waits(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["model-a", "model-b"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", (3, 8))
    waits = []
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: waits.append(seconds))
    attempts = []

    def fake_urlopen(req, timeout):
        attempts.append(req)
        raise http_error(429, "quota exceeded")

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(llm.LLMError):
        llm.complete_text("system", "user")

    assert len(attempts) == 6
    assert waits == [3, 8, 3, 8]
