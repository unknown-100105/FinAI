import json
from urllib.error import URLError

import llm.local_openai_compatible as local


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit=-1):
        return self.payload[:limit]


def configure(monkeypatch):
    monkeypatch.setenv("FINAI_LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("FINAI_LOCAL_LLM_MODEL", "qwen-local")


def test_local_model_is_disabled_without_configuration(monkeypatch):
    monkeypatch.delenv("FINAI_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("FINAI_LOCAL_LLM_MODEL", raising=False)
    status = local.local_model_status()
    assert status["status"] == "NOT_CONFIGURED"
    assert status["configured"] is False
    assert status["api_key_required"] is False


def test_partial_configuration_is_rejected(monkeypatch):
    monkeypatch.setenv("FINAI_LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.delenv("FINAI_LOCAL_LLM_MODEL", raising=False)
    status = local.local_model_status()
    assert status["status"] == "INVALID_CONFIGURATION"
    assert "both" in status["message"]


def test_remote_endpoint_is_rejected(monkeypatch):
    monkeypatch.setenv("FINAI_LOCAL_LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("FINAI_LOCAL_LLM_MODEL", "remote-model")
    status = local.local_model_status()
    assert status["status"] == "INVALID_CONFIGURATION"
    assert "loopback" in status["message"]


def test_endpoint_must_be_openai_v1_path(monkeypatch):
    monkeypatch.setenv("FINAI_LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/api")
    monkeypatch.setenv("FINAI_LOCAL_LLM_MODEL", "qwen-local")
    assert local.local_model_status()["status"] == "INVALID_CONFIGURATION"


def test_model_probe_confirms_exact_model_id(monkeypatch):
    configure(monkeypatch)
    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return FakeResponse({"data": [{"id": "qwen-local"}]})

    monkeypatch.setattr(local, "urlopen", fake_urlopen)
    status = local.local_model_status(probe=True)
    assert status["status"] == "READY"
    assert status["probe_performed"] is True
    assert seen["url"].endswith("/v1/models")
    assert seen["timeout"] <= 5


def test_model_probe_does_not_claim_unlisted_model_is_ready(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setattr(local, "urlopen", lambda *_args, **_kwargs: FakeResponse({"data": [{"id": "other"}]}))
    status = local.local_model_status(probe=True)
    assert status["status"] == "MODEL_NOT_LISTED"


def test_generation_uses_loopback_model_and_grounding_context(monkeypatch):
    configure(monkeypatch)
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse({"choices": [{"message": {"content": "A yield curve compares yields across maturities [1]."}}]})

    monkeypatch.setattr(local, "urlopen", fake_urlopen)
    result = local.generate_local_grounded_answer(
        user_text="Explain yield curves",
        language="Tamil",
        persona="stern",
        evidence=[{"title": "Yield curve", "source": "Fixture", "text": "A yield curve plots yield against maturity."}],
    )
    assert result["status"] == "GENERATED_LOCAL"
    assert result["api_key_required"] is False
    assert captured["url"].endswith("/v1/chat/completions")
    assert "Authorization" not in captured["headers"]
    system = captured["payload"]["messages"][0]["content"]
    user = captured["payload"]["messages"][1]["content"]
    assert "Tamil" in system
    assert "Stern Accountant" in system
    assert "A yield curve plots yield against maturity." in user
    assert captured["timeout"] == 30


def test_generation_handles_unreachable_local_server(monkeypatch):
    configure(monkeypatch)

    def fail(*_args, **_kwargs):
        raise URLError("offline")

    monkeypatch.setattr(local, "urlopen", fail)
    result = local.generate_local_grounded_answer(user_text="Explain risk")
    assert result["status"] == "UNAVAILABLE"
    assert result["reason"] == "LOCAL_SERVER_UNREACHABLE"


def test_generation_rejects_invalid_model_response(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setattr(local, "urlopen", lambda *_args, **_kwargs: FakeResponse({"choices": []}))
    result = local.generate_local_grounded_answer(user_text="Explain risk")
    assert result["status"] == "INVALID_MODEL_RESPONSE"
