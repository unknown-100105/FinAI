from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from trading_intelligence.walk_forward import run_walk_forward

client = TestClient(app)


def candles(n=170, slope=0.4):
    now = datetime.now(timezone.utc)
    result = []
    previous = 100.0
    for i in range(n):
        close = 100 + slope * i + 0.2 * ((i % 5) - 2)
        opening = previous
        result.append({
            "open": opening,
            "high": max(opening, close) + 0.5,
            "low": min(opening, close) - 0.5,
            "close": close,
            "volume": 1000 + i,
            "timestamp": (now - timedelta(days=n - i)).isoformat(),
        })
        previous = close
    return result


def payload(**changes):
    data = {
        "symbol": "TEST",
        "asset_class": "EQUITY",
        "timeframe": "1d",
        "source": "user_provided",
        "strategy": "momentum",
        "initial_capital": 100000,
        "risk_percent": 1,
        "max_position_percent": 20,
        "transaction_cost_bps": 10,
        "slippage_bps": 15,
        "bars": candles(),
        "folds": 3,
        "warmup_bars": 50,
    }
    data.update(changes)
    return data


def test_walk_forward_is_deterministic_and_chronological():
    p = payload()
    result = run_walk_forward(p)
    assert result == run_walk_forward(p)
    assert result["status"] == "WALK_FORWARD_RESEARCH"
    assert len(result["folds"]) == 3
    starts = [fold["test_start"] for fold in result["folds"]]
    assert starts == sorted(starts)
    assert len(set(starts)) == 3
    assert result["summary"]["fold_count"] == 3
    assert result["summary"]["net_pnl_sum_independent_folds"] == round(
        sum(fold["net_pnl"] for fold in result["folds"]), 2
    )
    fold_returns = [fold["return_percent"] for fold in result["folds"]]
    assert result["summary"]["mean_fold_return_percent"] == round(sum(fold_returns) / 3, 4)
    assert result["summary"]["fold_return_range_percent"] == round(max(fold_returns) - min(fold_returns), 4)
    assert result["summary"]["fold_return_stddev_percent"] >= 0
    median_return = sorted(fold_returns)[1]
    expected_mad = sorted(abs(value - median_return) for value in fold_returns)[1]
    assert result["summary"]["fold_return_median_abs_deviation_percent"] == round(expected_mad, 4)


def test_walk_forward_reports_fold_excess_return_against_raw_buy_hold_price():
    # Reuse the exact input snapshot: candles() generates fresh timestamps on
    # every call, so rebuilding the payload inside the loop compares different
    # datasets and makes the test nondeterministically fail with StopIteration.
    p = payload(folds=4)
    result = run_walk_forward(p)
    folds = result["folds"]
    bars = p["bars"]
    excess = []
    for fold in folds:
        expected_buy_hold = (
            (float(next(
                bar["close"] for bar in bars
                if bar["timestamp"] == fold["test_end"]
            )) / float(next(
                bar["open"] for bar in bars
                if bar["timestamp"] == fold["test_start"]
            )) - 1.0) * 100.0
        )
        assert fold["buy_hold_price_return_percent"] == round(expected_buy_hold, 4)
        assert fold["buy_hold_return_percent"] == fold["buy_hold_price_return_percent"]
        expected_excess = round(fold["return_percent"] - expected_buy_hold, 4)
        assert fold["excess_return_vs_buy_hold_price_percent"] == expected_excess
        excess.append(expected_excess)

    summary = result["summary"]
    assert summary["mean_excess_return_vs_buy_hold_price_percent"] == round(sum(excess) / len(excess), 4)
    assert summary["median_excess_return_vs_buy_hold_price_percent"] == round(
        (sorted(excess)[1] + sorted(excess)[2]) / 2, 4
    )
    assert summary["positive_excess_fold_rate_percent"] == round(
        sum(value > 0 for value in excess) / len(excess) * 100.0, 4
    )


def test_walk_forward_mad_uses_even_sample_median():
    result = run_walk_forward(payload(folds=4))
    returns = [fold["return_percent"] for fold in result["folds"]]
    center = (sorted(returns)[1] + sorted(returns)[2]) / 2
    deviations = sorted(abs(value - center) for value in returns)
    expected_mad = (deviations[1] + deviations[2]) / 2
    assert result["summary"]["median_fold_return_percent"] == round(center, 4)
    assert result["summary"]["fold_return_median_abs_deviation_percent"] == round(expected_mad, 4)


def test_walk_forward_downside_rms_matches_negative_fold_returns_only():
    result = run_walk_forward(payload(slope=-0.4))
    returns = [fold["return_percent"] for fold in result["folds"]]
    expected = (sum(min(0.0, value) ** 2 for value in returns) / len(returns)) ** 0.5
    assert result["summary"]["fold_downside_rms_percent"] == round(expected, 4)
    assert result["summary"]["fold_downside_rms_percent"] >= 0


def test_fold_trade_timestamps_never_escape_oos_window():
    result = run_walk_forward(payload())
    for fold in result["folds"]:
        assert fold["out_of_sample_bars"] >= 10
        assert 0 <= fold["exposure_percent"] <= 100
        if fold["first_trade_entry"]:
            assert datetime.fromisoformat(fold["first_trade_entry"]) >= datetime.fromisoformat(fold["test_start"])
            assert datetime.fromisoformat(fold["last_trade_exit"]) <= datetime.fromisoformat(fold["test_end"])


def test_walk_forward_rejects_insufficient_oos_bars():
    with pytest.raises(ValueError, match="out-of-sample candles"):
        run_walk_forward(payload(bars=candles(140), warmup_bars=100, folds=5))


@pytest.mark.parametrize("folds", [1, 6, 0, True, 3.0])
def test_walk_forward_rejects_invalid_fold_count(folds):
    with pytest.raises(ValueError, match="Folds must be an integer"):
        run_walk_forward(payload(folds=folds))


@pytest.mark.parametrize("warmup", [0, 49, 501, True, 50.0])
def test_walk_forward_rejects_invalid_warmup(warmup):
    with pytest.raises(ValueError, match="Warmup bars must be an integer"):
        run_walk_forward(payload(warmup_bars=warmup))


def test_walk_forward_api_returns_fold_summary():
    response = client.post("/api/v1/trading-intelligence/walk-forward", json=payload())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "WALK_FORWARD_RESEARCH"
    assert len(result["folds"]) == 3
    assert "not validated performance" in result["disclaimer"]


def test_walk_forward_api_rejects_extra_fields_and_short_history():
    extra = payload()
    extra["provider_key"] = "must not be accepted"
    assert client.post("/api/v1/trading-intelligence/walk-forward", json=extra).status_code == 422
    short = payload(bars=candles(59))
    assert client.post("/api/v1/trading-intelligence/walk-forward", json=short).status_code == 422


def test_walk_forward_folds_partition_every_oos_bar_without_gaps_or_overlap():
    p = payload(folds=4)
    result = run_walk_forward(p)
    folds = result["folds"]
    expected_oos = p["bars"][p["warmup_bars"]:]
    assert folds[0]["test_start"] == expected_oos[0]["timestamp"]
    assert folds[-1]["test_end"] == expected_oos[-1]["timestamp"]
    assert sum(fold["out_of_sample_bars"] for fold in folds) == len(expected_oos)
    for previous, current in zip(folds, folds[1:]):
        previous_end = datetime.fromisoformat(previous["test_end"])
        current_start = datetime.fromisoformat(current["test_start"])
        assert current_start > previous_end
        previous_index = next(
            i for i, bar in enumerate(p["bars"])
            if bar["timestamp"] == previous["test_end"]
        )
        assert p["bars"][previous_index + 1]["timestamp"] == current["test_start"]


def test_walk_forward_worst_fold_and_positive_fold_rate_match_fold_rows():
    result = run_walk_forward(payload())
    returns = [fold["return_percent"] for fold in result["folds"]]
    summary = result["summary"]
    assert summary["worst_fold_return_percent"] == min(returns)
    assert summary["positive_fold_rate_percent"] == round(
        sum(value > 0 for value in returns) / len(returns) * 100.0, 4
    )
    assert summary["negative_fold_count"] == sum(value < 0 for value in returns)
    assert summary["negative_fold_rate_percent"] == round(
        sum(value < 0 for value in returns) / len(returns) * 100.0, 4
    )
    assert summary["worst_fold_max_drawdown_percent"] == max(
        fold["max_drawdown_percent"] for fold in result["folds"]
    )


@pytest.mark.parametrize("mutation, message", [
    ("reverse", "strictly increasing"),
    ("duplicate", "strictly increasing"),
    ("naive", "timezone-aware timestamp"),
    ("missing", "timestamp string"),
])
def test_walk_forward_rejects_unordered_duplicate_or_invalid_timestamps(mutation, message):
    bars = candles()
    if mutation == "reverse":
        bars[60], bars[61] = bars[61], bars[60]
    elif mutation == "duplicate":
        bars[61]["timestamp"] = bars[60]["timestamp"]
    elif mutation == "naive":
        bars[60]["timestamp"] = "2026-01-01T00:00:00"
    else:
        bars[60]["timestamp"] = None
    with pytest.raises(ValueError, match=message):
        run_walk_forward(payload(bars=bars))


def test_walk_forward_rejects_duplicate_instants_with_different_timezone_offsets():
    p = payload()
    bars = p["bars"]
    instant = datetime.fromisoformat(bars[70]["timestamp"])
    # Two distinct ISO strings can encode the same UTC instant. The chronology
    # gate must normalize offsets before checking strict monotonicity.
    bars[70]["timestamp"] = instant.astimezone(
        timezone(timedelta(hours=5, minutes=30))
    ).isoformat()
    bars[71]["timestamp"] = instant.astimezone(timezone.utc).isoformat()
    with pytest.raises(ValueError, match="strictly increasing"):
        run_walk_forward(p)
