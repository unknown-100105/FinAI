import pytest

from trading_intelligence.walk_forward import run_walk_forward


@pytest.mark.parametrize("payload", [None, [], "not-an-object", 12])
def test_walk_forward_direct_call_requires_mapping(payload):
    with pytest.raises(ValueError, match="payload must be an object"):
        run_walk_forward(payload)


@pytest.mark.parametrize("bars", [None, "not-candles", b"bytes", {"timestamp": "x"}, 7])
def test_walk_forward_direct_call_requires_candle_sequence(bars):
    with pytest.raises(ValueError, match="bars must be a sequence"):
        run_walk_forward({"bars": bars})


@pytest.mark.parametrize(
    "capital",
    [
        pytest.param(True, id="boolean"),
        pytest.param(10**10000, id="integer-overflow"),
        pytest.param("not-a-number", id="not-numeric-text"),
        pytest.param(float("inf"), id="infinity"),
        pytest.param(1e13, id="above-engine-bound"),
    ],
)
def test_walk_forward_direct_call_rejects_invalid_capital(capital):
    # Satisfy the fold-size check before capital validation.
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    candles = []
    previous = 100.0
    for i in range(170):
        close = 100.0 + i * 0.2
        candles.append({
            "open": previous, "high": max(previous, close) + 1,
            "low": min(previous, close) - 1, "close": close, "volume": 1000,
            "timestamp": (now - timedelta(days=170-i)).isoformat(),
        })
        previous = close
    with pytest.raises(ValueError, match="Initial capital"):
        run_walk_forward({"bars": candles, "initial_capital": capital, "strategy": "momentum"})
