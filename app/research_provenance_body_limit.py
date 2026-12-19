"""ASGI size guard for the opt-in provenance research endpoint."""
from __future__ import annotations

import json
from typing import Any, Callable

PROVENANCE_RESEARCH_PATH = "/api/v1/research/provenance/rank"
PROVENANCE_RESEARCH_PATHS = frozenset({PROVENANCE_RESEARCH_PATH, "/api/v1/research/provenance/store"})
DEFAULT_PROVENANCE_BODY_LIMIT = 128 * 1024


class ProvenanceResearchBodyLimitMiddleware:
    """Bound provenance payload buffering before JSON validation."""

    def __init__(self, app: Callable[..., Any], limit: int = DEFAULT_PROVENANCE_BODY_LIMIT):
        if type(limit) is not int or limit <= 0:
            raise ValueError("limit must be a positive integer")
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if (
            scope.get("type") != "http"
            or scope.get("method", "").upper() != "POST"
            or scope.get("path") not in PROVENANCE_RESEARCH_PATHS
        ):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length is not None:
            try:
                declared_length = int(raw_length)
            except (TypeError, ValueError):
                await self._reject(send, 400, "INVALID_CONTENT_LENGTH", "Invalid Content-Length header.")
                return
            if declared_length < 0:
                await self._reject(send, 400, "INVALID_CONTENT_LENGTH", "Invalid Content-Length header.")
                return
            if declared_length > self.limit:
                await self._reject(send, 413, "PROVENANCE_BODY_TOO_LARGE", "Provenance research requests must be 128 KiB or smaller.")
                return

        body = bytearray()
        while True:
            message = await receive()
            if message.get("type") == "http.disconnect":
                return
            if message.get("type") != "http.request":
                continue
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.limit:
                await self._reject(send, 413, "PROVENANCE_BODY_TOO_LARGE", "Provenance research requests must be 128 KiB or smaller.")
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay_receive():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)

    async def _reject(self, send, status: int, code: str, detail: str):
        payload = json.dumps({"detail": detail, "code": code, "limit_bytes": self.limit}).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": payload})
