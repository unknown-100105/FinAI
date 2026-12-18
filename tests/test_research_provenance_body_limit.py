"""Streaming request-size guard tests for provenance ranking."""
import asyncio

from app.research_provenance_body_limit import ProvenanceResearchBodyLimitMiddleware, PROVENANCE_RESEARCH_PATH


def scope(path=PROVENANCE_RESEARCH_PATH, method="POST", headers=None):
    return {"type": "http", "method": method, "path": path, "headers": headers or []}


def run_middleware(scope_value, messages, limit=8):
    consumed = 0
    response = []

    async def receive():
        nonlocal consumed
        consumed += 1
        if messages:
            return messages.pop(0)
        return {"type": "http.request", "body": b"", "more_body": False}

    async def app(app_scope, app_receive, send):
        replay = await app_receive()
        response.append(replay)

    async def send(message):
        response.append(message)

    middleware = ProvenanceResearchBodyLimitMiddleware(app, limit=limit)
    asyncio.run(middleware(scope_value, receive, send))
    return response, consumed


def test_declared_oversize_rejected_before_body_read():
    response, consumed = run_middleware(scope(headers=[(b"content-length", b"9")]), [])
    assert response[0]["status"] == 413
    assert response[1]["body"]
    assert consumed == 0


def test_chunked_oversize_rejected_when_actual_bytes_exceed_limit():
    response, consumed = run_middleware(scope(), [
        {"type": "http.request", "body": b"1234", "more_body": True},
        {"type": "http.request", "body": b"56789", "more_body": False},
    ])
    assert response[0]["status"] == 413
    assert response[1]["body"]
    assert consumed == 2


def test_bounded_body_replayed_to_application():
    response, consumed = run_middleware(scope(headers=[(b"content-length", b"4")]), [
        {"type": "http.request", "body": b"1234", "more_body": False},
    ])
    assert response[0]["body"] == b"1234"
    assert consumed == 1


def test_store_route_enforces_declared_body_limit():
    response, consumed = run_middleware(
        scope(path="/api/v1/research/provenance/store", headers=[(b"content-length", b"9")]),
        [],
    )
    assert response[0]["status"] == 413
    assert consumed == 0


def test_non_target_route_passes_through_unchanged():
    original = {"type": "http.request", "body": b"", "more_body": False}
    response, consumed = run_middleware(scope(path="/api/v1/chat"), [original])
    assert response == [original]
    assert consumed == 1
