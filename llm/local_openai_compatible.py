"""Optional local OpenAI-compatible chat inference.

The adapter deliberately accepts loopback HTTP endpoints only. It requires no API
key, never downloads weights, and is not enabled until both environment variables
are configured by the operator.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
from dataclasses import dataclass
from typing import Any, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


@dataclass(frozen=True)
class LocalModelConfig:
    base_url: str
    model_id: str
    timeout_seconds: int


def _load_config() -> tuple[LocalModelConfig | None, str | None]:
    base_url = os.environ.get("FINAI_LOCAL_LLM_BASE_URL", "").strip()
    model_id = os.environ.get("FINAI_LOCAL_LLM_MODEL", "").strip()

    if not base_url and not model_id:
        return None, None
    if not base_url or not model_id:
        return None, "Set both FINAI_LOCAL_LLM_BASE_URL and FINAI_LOCAL_LLM_MODEL."

    try:
        parsed = urlsplit(base_url)
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return None, "The local model endpoint URL is invalid."

    try:
        is_loopback_ip = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loopback_ip = False

    # Require a literal loopback IP; hostnames depend on local DNS/hosts-file resolution.
    if parsed.scheme != "http" or not is_loopback_ip:
        return None, "The local model endpoint must use HTTP on a literal loopback IP (127.0.0.1 or ::1)."
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return None, "Credentials, query strings and fragments are not accepted in the endpoint URL."
    if parsed.path.rstrip("/") != "/v1":
        return None, "The local model endpoint must end in /v1 (for example http://127.0.0.1:11434/v1)."
    if port is not None and not (1 <= port <= 65535):
        return None, "The local model endpoint port is invalid."
    if len(model_id) > 160 or any(ord(char) < 32 for char in model_id):
        return None, "The configured local model identifier is invalid."

    try:
        timeout = int(os.environ.get("FINAI_LOCAL_LLM_TIMEOUT_SECONDS", "30"))
    except ValueError:
        return None, "FINAI_LOCAL_LLM_TIMEOUT_SECONDS must be an integer from 5 to 120."
    if not 5 <= timeout <= 120:
        return None, "FINAI_LOCAL_LLM_TIMEOUT_SECONDS must be from 5 to 120."

    return LocalModelConfig(base_url.rstrip("/"), model_id, timeout), None


class _RejectRedirectHandler(HTTPRedirectHandler):
    """Prevent prompt/evidence payloads from leaving the configured loopback host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request_json(url: str, *, method: str = "GET", payload: Mapping[str, Any] | None = None,
                  timeout: int = 5) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    # urllib follows redirects by default; never allow prompts/evidence to reach another host.
    opener = build_opener(ProxyHandler({}), _RejectRedirectHandler())
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Local model response exceeded the 2 MB limit.")
    decoded = json.loads(raw.decode("utf-8"))
    if not isinstance(decoded, dict):
        raise ValueError("Local model returned a non-object JSON response.")
    return decoded


def local_model_status(*, probe: bool = False) -> dict[str, Any]:
    config, error = _load_config()
    if config is None:
        status = "NOT_CONFIGURED" if error is None else "INVALID_CONFIGURATION"
        return {
            "status": status,
            "configured": False,
            "provider": "openai_compatible_loopback",
            "endpoint": None,
            "model_id": None,
            "probe_performed": False,
            "completion_verified": False,
            "api_key_required": False,
            "message": error or (
                "No local language model is configured. FinAI continues in deterministic and retrieval-only mode."
            ),
        }

    base = {
        "configured": True,
        "provider": "openai_compatible_loopback",
        "endpoint": config.base_url,
        "model_id": config.model_id,
        "api_key_required": False,
    }
    if not probe:
        return {
            **base,
            "status": "CONFIGURED_UNPROBED",
            "probe_performed": False,
            "completion_verified": False,
            "message": "Configuration is present, but the local model has not been tested. This does not prove that inference works.",
        }

    try:
        response = _request_json(config.base_url + "/models", timeout=min(5, config.timeout_seconds))
        entries = response.get("data")
        model_ids = [
            str(item.get("id", "")).strip()
            for item in entries
            if isinstance(item, dict) and item.get("id")
        ] if isinstance(entries, list) else []
        if config.model_id not in model_ids:
            return {
                **base,
                "status": "MODEL_NOT_LISTED",
                "probe_performed": True,
                "completion_verified": False,
                "available_model_count": len(model_ids),
                "message": "The local server responded, but the configured model identifier was not present in its model list.",
            }
    except HTTPError as exc:
        return {
            **base, "status": "UNAVAILABLE", "probe_performed": True,
            "completion_verified": False,
            "message": "The local model server returned HTTP " + str(exc.code) + " while listing models.",
        }
    except (URLError, socket.timeout, TimeoutError, OSError):
        return {
            **base, "status": "UNAVAILABLE", "probe_performed": True,
            "completion_verified": False,
            "message": "The local model server could not be reached on the configured loopback endpoint.",
        }
    except (ValueError, TypeError, KeyError):
        return {
            **base, "status": "INVALID_SERVER_RESPONSE", "probe_performed": True,
            "completion_verified": False,
            "message": "The local model server returned an invalid model-list response.",
        }

    # Verify real inference with a fixed, non-sensitive prompt. The probe never
    # sends the user's question, retrieved documents or account information.
    try:
        completion = _request_json(
            config.base_url + "/chat/completions",
            method="POST",
            payload={
                "model": config.model_id,
                "messages": [{
                    "role": "user",
                    "content": "Reply with a short acknowledgement that the FinAI local model probe succeeded.",
                }],
                "temperature": 0,
                "max_tokens": 32,
            },
            timeout=min(20, config.timeout_seconds),
        )
        choices = completion.get("choices")
        message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            content = "\n".join(
                str(part.get("text", ""))
                for part in content if isinstance(part, dict) and part.get("type") == "text"
            )
        if not isinstance(content, str) or not content.strip():
            return {
                **base,
                "status": "COMPLETION_FAILED",
                "probe_performed": True,
                "completion_verified": False,
                "model_listed": True,
                "message": "The model is listed by the local server but did not return a non-empty chat completion.",
            }
        return {
            **base,
            "status": "READY",
            "probe_performed": True,
            "completion_verified": True,
            "model_listed": True,
            "completion_chars": len(content.strip()),
            "message": "The local server listed the configured model and returned a successful test completion. This verifies availability, not answer quality or financial accuracy.",
        }
    except HTTPError as exc:
        return {
            **base,
            "status": "COMPLETION_UNAVAILABLE",
            "probe_performed": True,
            "completion_verified": False,
            "model_listed": True,
            "message": "The model is listed, but its chat-completion endpoint returned HTTP " + str(exc.code) + ".",
        }
    except (URLError, socket.timeout, TimeoutError, OSError):
        return {
            **base,
            "status": "COMPLETION_UNAVAILABLE",
            "probe_performed": True,
            "completion_verified": False,
            "model_listed": True,
            "message": "The model is listed, but the local chat-completion endpoint could not be reached in time.",
        }
    except (ValueError, TypeError, KeyError):
        return {
            **base,
            "status": "INVALID_COMPLETION_RESPONSE",
            "probe_performed": True,
            "completion_verified": False,
            "model_listed": True,
            "message": "The local model returned an invalid chat-completion response.",
        }

def generate_local_grounded_answer(
    *,
    user_text: str,
    language: str = "English",
    persona: str = "neutral",
    evidence: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    config, error = _load_config()
    if config is None:
        return {
            "status": "NOT_CONFIGURED" if error is None else "INVALID_CONFIGURATION",
            "reason": error or "Local model is not configured.",
        }

    persona_instruction = {
        "neutral": "Use a clear, balanced and professional tone.",
        "encouraging": "Be warm and encouraging without exaggerating outcomes or minimizing risk.",
        "hype": "Use an energetic Financial Hype Man voice, but never hype an investment, promise returns or soften a material risk.",
        "strict": "Be concise, skeptical and risk-conscious, like a careful accountant.",
        "stern": "Use the Stern Accountant persona: precise, direct and explicit about assumptions, costs and downside.",
    }.get(persona, "Use a clear, balanced and professional tone.")

    evidence_items = []
    for index, item in enumerate(list(evidence)[:5], start=1):
        excerpt = str(item.get("text", "")).strip()
        if not excerpt:
            continue
        evidence_items.append({
            "citation": "[" + str(index) + "]",
            "title": str(item.get("title") or item.get("source") or "Local document")[:200],
            "source": str(item.get("source") or "")[:200],
            "date": str(item.get("date") or "")[:80],
            "url": str(item.get("url") or "")[:500],
            "excerpt": excerpt[:1800],
        })

    system_prompt = (
        "You are FinAI, a finance education and analysis assistant. "
        "Reply in " + str(language)[:40] + ". " + persona_instruction + "\n"
        "Safety and evidence rules:\n"
        "1. Do not invent current prices, quotes, news, laws, tax rules, rates, filings or provider data.\n"
        "2. Use the supplied evidence excerpts for source-specific factual claims. Cite them inline as [1], [2], etc. Do not invent citations.\n"
        "3. If no relevant evidence is supplied, give only general educational explanation and clearly say that current/source-specific facts were not verified.\n"
        "4. Do not promise returns, give certainty about future prices, or present a heuristic score as a probability.\n"
        "5. Do not claim to have checked bank, broker, exchange or live market data.\n"
        "6. Do not perform or replace deterministic calculations. If the question requires a calculation not supplied in verified context, ask for the missing inputs or direct the user to the relevant calculator.\n"
        "7. Distinguish facts, assumptions and uncertainty. Avoid personalized buy/sell recommendations.\n"
    )
    user_message = (
        "User question:\n" + str(user_text)[:4000] +
        "\n\nLocal retrieved evidence (may be empty):\n" +
        json.dumps(evidence_items, ensure_ascii=False)
    )
    try:
        max_tokens = int(os.environ.get("FINAI_LOCAL_LLM_MAX_TOKENS", "700"))
    except ValueError:
        max_tokens = 700
    max_tokens = min(1600, max(128, max_tokens))

    payload = {
        "model": config.model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    try:
        response = _request_json(
            config.base_url + "/chat/completions",
            method="POST",
            payload=payload,
            timeout=config.timeout_seconds,
        )
        choices = response.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("Missing completion choice.")
        message = choices[0].get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            content = "\n".join(
                str(part.get("text", ""))
                for part in content if isinstance(part, dict) and part.get("type") == "text"
            )
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Empty completion content.")
        return {
            "status": "GENERATED_LOCAL",
            "provider": "openai_compatible_loopback",
            "model_id": config.model_id,
            "response": content.strip()[:12000],
            "evidence_count": len(evidence_items),
            "api_key_required": False,
        }
    except HTTPError as exc:
        return {"status": "UNAVAILABLE", "reason": "LOCAL_SERVER_HTTP_ERROR", "http_status": exc.code}
    except (URLError, socket.timeout, TimeoutError, OSError):
        return {"status": "UNAVAILABLE", "reason": "LOCAL_SERVER_UNREACHABLE"}
    except (ValueError, TypeError, KeyError):
        return {"status": "INVALID_MODEL_RESPONSE", "reason": "LOCAL_MODEL_RESPONSE_INVALID"}
