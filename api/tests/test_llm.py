from app import llm


def test_missing_key_returns_safe_llm_error():
    try:
        llm.complete_text("system", "user")
    except llm.LLMError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("missing key did not raise LLMError")


def test_empty_answer_is_llm_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(llm, "_models", lambda: ["test-model"])
    monkeypatch.setattr(llm, "RETRY_DELAYS", ())

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            pass

        def read(self):
            return b'{"candidates":[{"content":{"parts":[]}}]}'

    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: Response())

    try:
        llm.complete_text("system", "user")
    except llm.LLMError as exc:
        assert "empty response" in str(exc)
    else:
        raise AssertionError("empty answer did not raise LLMError")
