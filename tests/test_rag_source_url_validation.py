import pytest

from rag.hybrid_retriever import _safe_source_url


@pytest.mark.parametrize(
    "candidate",
    [
        "https://example.com",
        "http://example.org/official/source",
        "  https://example.net/source?q=finance  ",
    ],
)
def test_source_url_accepts_http_and_https_and_trims(candidate):
    expected = candidate.strip()
    assert _safe_source_url(candidate) == expected


@pytest.mark.parametrize(
    "candidate",
    [
        None,
        "",
        "   ",
        "javascript:alert(1)",
        "data:text/html,unsafe",
        "ftp://example.com/source",
        "https:///missing-host",
        "https://user:password@example.com/private",
        "https://example.com:invalid/source",
        "https://example.com:99999/source",
    ],
)
def test_source_url_rejects_unsafe_or_malformed_values(candidate):
    assert _safe_source_url(candidate) is None
