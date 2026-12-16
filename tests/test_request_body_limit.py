import asyncio

from app.request_body_limit import ImportBodyLimitMiddleware, IMPORT_PATH, MARKET_DATA_IMPORT_PATH


def _scope(path=IMPORT_PATH, method="POST", headers=None):
    return {
        "type": "http",
        "method": method,
        "path": path,
        "headers": headers or [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
        "scheme": "http",
    }


def _run(middleware, scope, messages):
    events = []
    receive_calls = 0

    async def receive():
        nonlocal receive_calls
        receive_calls += 1
        if messages:
            return messages.pop(0)
        return {"type": "http.disconnect"}

    async def send(message):
        events.append(message)

    asyncio.run(middleware(scope, receive, send))
    return events, receive_calls


def _downstream_capture(captured):
    async def app(scope, receive, send):
        chunks = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                break
            chunks.extend(message.get("body", b""))
            if not message.get("more_body", False):
                break
        captured.append(bytes(chunks))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})
    return app


def _status(events):
    return next(event["status"] for event in events if event["type"] == "http.response.start")


def test_rejects_oversized_content_length_before_reading_body():
    captured = []
    middleware = ImportBodyLimitMiddleware(_downstream_capture(captured), limit=5)
    events, calls = _run(
        middleware,
        _scope(headers=[(b"content-length", b"6")]),
        [{"type": "http.request", "body": b"abcdef", "more_body": False}],
    )
    assert _status(events) == 413
    assert calls == 0
    assert captured == []


def test_rejects_chunked_body_when_actual_stream_exceeds_limit():
    captured = []
    middleware = ImportBodyLimitMiddleware(_downstream_capture(captured), limit=5)
    events, _ = _run(
        middleware,
        _scope(),
        [
            {"type": "http.request", "body": b"abc", "more_body": True},
            {"type": "http.request", "body": b"def", "more_body": False},
        ],
    )
    assert _status(events) == 413
    assert captured == []


def test_replays_bounded_body_to_downstream_once():
    captured = []
    middleware = ImportBodyLimitMiddleware(_downstream_capture(captured), limit=5)
    events, _ = _run(
        middleware,
        _scope(),
        [
            {"type": "http.request", "body": b"ab", "more_body": True},
            {"type": "http.request", "body": b"cde", "more_body": False},
        ],
    )
    assert _status(events) == 200
    assert captured == [b"abcde"]


def test_non_import_route_is_not_buffered_by_this_guard():
    captured = []
    middleware = ImportBodyLimitMiddleware(_downstream_capture(captured), limit=5)
    events, calls = _run(
        middleware,
        _scope(path="/api/v1/chat", method="POST"),
        [{"type": "http.request", "body": b"abcdef", "more_body": False}],
    )
    assert _status(events) == 200
    assert calls == 1
    assert captured == [b"abcdef"]


def test_market_data_import_path_is_also_stream_limited():
    captured = []
    middleware = ImportBodyLimitMiddleware(_downstream_capture(captured), limit=5)
    events, calls = _run(
        middleware,
        _scope(path=MARKET_DATA_IMPORT_PATH, headers=[(b"content-length", b"6")]),
        [{"type": "http.request", "body": b"abcdef", "more_body": False}],
    )
    assert _status(events) == 413
    assert calls == 0
    assert captured == []
    body = next(event["body"] for event in events if event["type"] == "http.response.body")
    assert b"Market-data imports" in body
    assert b"5 bytes" in body
