"""ASGI request-size guard for the paper-trading backup import endpoint.

FastAPI parses JSON bodies before invoking route functions, so route-level size
checks alone do not prevent oversized request bodies from being buffered. This
middleware buffers only the import route, enforces the byte limit while streaming,
and replays a bounded body to the downstream app.
"""
from __future__ import annotations

import json
from typing import Any, Callable

IMPORT_PATH = "/api/v1/paper-trading/import"
MARKET_DATA_IMPORT_PATH = "/api/v1/trading-intelligence/market-data/import"
IMPORT_PATHS = {
    "/api/v1/paper-trading/import": "Paper-trading backups",
    "/api/v1/trading-intelligence/market-data/import": "Market-data imports",
}
DEFAULT_IMPORT_BODY_LIMIT = 10 * 1024 * 1024


class ImportBodyLimitMiddleware:
    """Limit import request bodies by actual streamed bytes, not only headers."""

    def __init__(self, app: Callable[..., Any], limit: int = DEFAULT_IMPORT_BODY_LIMIT):
        if type(limit) is not int or limit <= 0:
            raise ValueError("limit must be a positive integer")
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if (
            scope.get("type") != "http"
            or scope.get("method", "").upper() != "POST"
            or scope.get("path") not in IMPORT_PATHS
        ):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length is not None:
            try:
                declared_length = int(raw_length)
            except (TypeError, ValueError):
                declared_length = -1
            if declared_length > self.limit:
                await self._reject(send, scope.get("path"))
                return

        body = bytearray()
        while True:
            message = await receive()
            if message.get("type") == "http.disconnect":
                return
            if message.get("type") != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > self.limit:
                await self._reject(send, scope.get("path"))
                return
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

    async def _reject(self, send, path):
        payload = json.dumps(
            {
                "detail": f"{IMPORT_PATHS.get(path, 'Import payloads')} must not exceed {self.limit} bytes.",
                "code": "IMPORT_BODY_TOO_LARGE",
                "limit_bytes": self.limit,
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})
