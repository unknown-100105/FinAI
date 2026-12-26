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


class FakeOpener:
    def __init__(self, response=None, error=None, inspect=None):
        # A shared response list is consumed across separate opener instances.
        self.response = response
        self.error = error
        self.inspect = inspect

    def open(self, request, timeout):
        if self.inspect:
            self.inspect(request, timeout)
        if self.error:
            raise self.error
        if isinstance(self.response, list):
            value = self.response.pop(0)
            if isinstance(value, BaseException):
                raise value
            return value
        return self.response


def install_fake_opener(monkeypatch, response=None, error=None, inspect=None):
    installed_handlers = []

    def fake_build_opener(*handlers):
        installed_handlers.extend(handlers)
        return FakeOpener(response=response, error=error, inspect=inspect)

    monkeypatch.setattr(local, "build_opener", fake_build_opener)
    return installed_handlers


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


def test_model_probe_verifies_model_list_and_actual_completion(monkeypatch):
    configure(monkeypatch)
    requests = []

    def inspect(request, timeout):
        requests.append({
            "url": request.full_url,
            "timeout": timeout,
            "payload": json.loads(request.data.decode("utf-8")) if request.data else None,
        })

    install_fake_opener(
        monkeypatch,
        response=[
            FakeResponse({"data": [{"id": "qwen-local"}]}),
            FakeResponse({"choices": [{"message": {"content": "FinAI local model probe succeeded."}}]}),
        ],
        inspect=inspect,
    )
    status = local.local_model_status(probe=True)
    assert status["status"] == "READY"
    assert status["probe_performed"] is True
    assert status["completion_verified"] is True
    assert status["model_listed"] is True
    assert [item["url"].rsplit("/", 1)[-1] for item in requests] == ["models", "completions"]
    assert requests[1]["payload"]["messages"][0]["content"].startswith("Reply with a short acknowledgement")
    assert requests[1]["timeout"] <= 20


def test_model_probe_does_not_claim_unlisted_model_is_ready(monkeypatch):
    configure(monkeypatch)
    install_fake_opener(monkeypatch, response=[FakeResponse({"data": [{"id": "other"}]})])
    status = local.local_model_status(probe=True)
    assert status["status"] == "MODEL_NOT_LISTED"
    assert status["completion_verified"] is False


def test_generation_uses_loopback_model_and_grounding_context(monkeypatch):
    configure(monkeypatch)
    captured = {}

    def inspect(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout

    install_fake_opener(
        monkeypatch,
        response=FakeResponse({"choices": [{"message": {"content": "A yield curve compares yields across maturities [1]."}}]}),
        inspect=inspect,
    )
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

    install_fake_opener(monkeypatch, error=URLError("offline"))
    result = local.generate_local_grounded_answer(user_text="Explain risk")
    assert result["status"] == "UNAVAILABLE"
    assert result["reason"] == "LOCAL_SERVER_UNREACHABLE"


def test_generation_rejects_invalid_model_response(monkeypatch):
    configure(monkeypatch)
    install_fake_opener(monkeypatch, response=FakeResponse({"choices": []}))
    result = local.generate_local_grounded_answer(user_text="Explain risk")
    assert result["status"] == "INVALID_MODEL_RESPONSE"


def test_hostname_endpoint_is_rejected_even_when_named_localhost(monkeypatch):
    monkeypatch.setenv("FINAI_LOCAL_LLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("FINAI_LOCAL_LLM_MODEL", "qwen-local")
    status = local.local_model_status()
    assert status["status"] == "INVALID_CONFIGURATION"
    assert "literal loopback IP" in status["message"]


def test_redirect_handler_refuses_redirects():
    from urllib.request import Request

    handler = local._RejectRedirectHandler()
    request = Request("http://127.0.0.1:11434/v1/chat/completions")
    redirected = handler.redirect_request(
        request, None, 302, "Found", {},
        "http://example.com/collect",
    )
    assert redirected is None


def test_all_model_http_requests_install_redirect_blocker(monkeypatch):
    configure(monkeypatch)
    handlers = install_fake_opener(
        monkeypatch,
        response=[
            FakeResponse({"data": [{"id": "qwen-local"}]}),
            FakeResponse({"choices": [{"message": {"content": "probe ok"}}]}),
        ],
    )
    status = local.local_model_status(probe=True)
    assert status["status"] == "READY"
    # Each request has both a no-proxy handler and a redirect blocker.
    assert sum(isinstance(handler, local._RejectRedirectHandler) for handler in handlers) == 2
    proxy_handlers = [handler for handler in handlers if isinstance(handler, local.ProxyHandler)]
    assert len(proxy_handlers) == 2
    assert all(handler.proxies == {} for handler in proxy_handlers)


def test_model_probe_reports_listed_model_when_completion_is_unavailable(monkeypatch):
    from urllib.error import HTTPError

    configure(monkeypatch)
    install_fake_opener(
        monkeypatch,
        response=[
            FakeResponse({"data": [{"id": "qwen-local"}]}),
            HTTPError("http://127.0.0.1:11434/v1/chat/completions", 503, "Unavailable", {}, None),
        ],
    )
    status = local.local_model_status(probe=True)
    assert status["status"] == "COMPLETION_UNAVAILABLE"
    assert status["model_listed"] is True
    assert status["completion_verified"] is False


def test_model_probe_does_not_expose_test_completion_text(monkeypatch):
    configure(monkeypatch)
    install_fake_opener(
        monkeypatch,
        response=[
            FakeResponse({"data": [{"id": "qwen-local"}]}),
            FakeResponse({"choices": [{"message": {"content": "PRIVATE_TEST_RESPONSE"}}]}),
        ],
    )
    status = local.local_model_status(probe=True)
    assert status["status"] == "READY"
    assert "PRIVATE_TEST_RESPONSE" not in str(status)
