"""Streaming body-size tests for the cyclic stress research API guard."""
import asyncio

from app.cyclic_research_body_limit import CyclicResearchBodyLimitMiddleware, CYCLIC_RESEARCH_PATH


def make_scope(path=CYCLIC_RESEARCH_PATH, method="POST", headers=None):
    return {
        "type": "http",
        "method": method,
        "path": path,
        "headers": headers or [],
    }


def run(scope, events, downstream, limit=5):
    sent = []
    receive_count = 0

    async def receive():
        nonlocal receive_count
        receive_count += 1
        if events:
            return events.pop(0)
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    middleware = CyclicResearchBodyLimitMiddleware(downstream, limit=limit)
    asyncio.run(middleware(scope, receive, send))
    return sent, receive_count


def response_status(messages):
    starts = [message for message in messages if message["type"] == "http.response.start"]
    return starts[0]["status"] if starts else None


def test_declared_oversize_rejected_without_reading_body():
    messages, receive_count = run(
        make_scope(headers=[(b"content-length", b"6")]),
        [{"type": "http.request", "body": b"abcdef", "more_body": False}],
        lambda *_: None,
    )
    assert response_status(messages) == 413
    assert receive_count == 0
    body = messages[-1]["body"]
    assert b"RESEARCH_BODY_TOO_LARGE" in body


def test_chunked_body_over_limit_is_rejected():
    async def downstream(scope, receive, send):
        raise AssertionError("oversized body should never reach downstream")

    messages, _ = run(
        make_scope(),
        [
            {"type": "http.request", "body": b"123", "more_body": True},
            {"type": "http.request", "body": b"456", "more_body": False},
        ],
        downstream,
    )
    assert response_status(messages) == 413


def test_bounded_body_is_replayed_exactly_once():
    received = []

    async def downstream(scope, receive, send):
        message = await receive()
        received.append(message)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": message["body"]})

    messages, _ = run(
        make_scope(headers=[(b"content-length", b"5")]),
        [{"type": "http.request", "body": b"123", "more_body": True},
         {"type": "http.request", "body": b"45", "more_body": False}],
        downstream,
    )
    assert response_status(messages) == 200
    assert received[0]["body"] == b"12345"
    assert received[0]["more_body"] is False
    assert messages[-1]["body"] == b"12345"


def test_non_target_requests_are_passed_through_without_buffering():
    events = [{"type": "http.request", "body": b"large", "more_body": True},
               {"type": "http.request", "body": b"body", "more_body": False}]
    received = []

    async def downstream(scope, receive, send):
        first = await receive()
        second = await receive()
        received.extend([first, second])

    messages, receive_count = run(make_scope(path="/api/v1/chat"), events, downstream)
    assert messages == []
    assert receive_count == 2
    assert [message["body"] for message in received] == [b"large", b"body"]


def test_wrong_method_and_non_http_scopes_are_passed_through():
    received = []

    async def downstream(scope, receive, send):
        received.append(scope["type"])

    for scope in (make_scope(method="GET"), { "type": "websocket", "path": CYCLIC_RESEARCH_PATH, "method": "POST", "headers": []}):
        messages, _ = run(scope, [], downstream)
        assert messages == []
    assert received == ["http", "websocket"]
