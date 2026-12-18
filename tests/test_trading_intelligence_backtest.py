from datetime import datetime,timedelta,timezone
import pytest
from fastapi.testclient import TestClient
from app.main import app
from trading_intelligence.backtest import MIN_HISTORY,run_backtest
client=TestClient(app)
def bars(n=80,slope=.4):
 now=datetime.now(timezone.utc);out=[];prev=100.
 for i in range(n):
  close=100+slope*i+.2*((i%5)-2);opening=prev
  out.append({"open":opening,"high":max(opening,close)+.5,"low":min(opening,close)-.5,"close":close,"volume":1000+i,"timestamp":(now-timedelta(days=n-i)).isoformat()})
  prev=close
 return out
def payload(strategy="momentum",bars0=None,**changes):
 data={"symbol":"TEST","asset_class":"EQUITY","timeframe":"1d","source":"user_provided","strategy":strategy,"initial_capital":100000,"risk_percent":1,"max_position_percent":20,"transaction_cost_bps":10,"slippage_bps":15,"max_volume_participation_percent":10,"bars":bars()}
 data.update(changes)
 if bars0 is not None:data["bars"]=bars0
 return data
def test_backtest_is_deterministic_and_fills_next_open():
 p=payload();a=run_backtest(p);assert a==run_backtest(p)
 assert a["status"]=="BACKTESTED" and a["metrics"]["total_trades"]>0
 assert a["trades"][0]["entry_timestamp"]==p["bars"][50]["timestamp"]
def test_flat_series_does_not_trade():
 raw=bars(slope=0)
 for b in raw:b.update(open=100,high=101,low=99,close=100)
 result=run_backtest(payload(bars0=raw))
 assert result["metrics"]["total_trades"]==0 and result["metrics"]["net_pnl"]==0
def test_bad_timestamps_rejected():
 raw=bars();raw[-1]["timestamp"]="bad"
 with pytest.raises(ValueError,match="ISO-8601"):run_backtest(payload(bars0=raw))
 raw=bars();raw[-1]["timestamp"]=datetime.now().isoformat()
 with pytest.raises(ValueError,match="timezone offset"):run_backtest(payload(bars0=raw))
def test_reverse_timestamps_rejected():
 raw=bars();raw[-1],raw[-2]=raw[-2],raw[-1]
 with pytest.raises(ValueError,match="strictly chronological"):run_backtest(payload(bars0=raw))
def test_ohlc_and_nonfinite_rejected():
 raw=bars();raw[-1]["high"]=raw[-1]["low"]-1
 with pytest.raises(ValueError,match="OHLC range"):run_backtest(payload(bars0=raw))
 raw=bars();raw[-1]["close"]=float("nan")
 with pytest.raises(ValueError,match="finite"):run_backtest(payload(bars0=raw))

@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
def test_direct_backtest_rejects_boolean_ohlcv_values(field):
 raw=bars()
 raw[-1][field]=True
 with pytest.raises(ValueError, match="must be numeric, not boolean"):
  run_backtest(payload(bars0=raw))
def test_costs_reduce_pnl_and_are_reported():
 no_cost=run_backtest(payload(transaction_cost_bps=0,slippage_bps=0))
 costly=run_backtest(payload(transaction_cost_bps=100,slippage_bps=100))
 assert costly["metrics"]["net_pnl"]<=no_cost["metrics"]["net_pnl"]
 assert costly["metrics"]["total_costs"]>0
def test_position_notional_cap_is_respected():
 result=run_backtest(payload(max_position_percent=1))
 assert result["trades"]
 for t in result["trades"]:assert t["entry_notional"]<=t["position_cap_notional"]+.01
def test_stop_wins_when_both_stop_and_target_hit():
 raw=bars(n=51,slope=.4);raw[-1]["high"]=raw[-1]["close"]+50;raw[-1]["low"]=raw[-1]["open"]-50
 result=run_backtest(payload(bars0=raw))
 assert result["trades"] and result["trades"][0]["exit_reason"]=="STOP"
def test_final_position_liquidated_at_end_of_sample():
 result=run_backtest(payload(bars0=bars(n=51,slope=.3)))
 assert result["trades"] and result["trades"][-1]["exit_reason"]=="END_OF_DATA"
 assert result["trades"][-1]["exit_timestamp"]==result["last_timestamp"]
def test_short_positions_supported():
 result=run_backtest(payload(bars0=bars(slope=-.5)))
 assert result["trades"] and result["trades"][0]["side"]=="SHORT"
 assert all(t["quantity"]>0 for t in result["trades"])
def test_short_history_rejected():
 with pytest.raises(ValueError,match="at least 50"):run_backtest(payload(bars0=bars(n=MIN_HISTORY-1)))
def test_backtest_api_returns_metrics_and_curve():
 response=client.post("/api/v1/trading-intelligence/backtest",json=payload())
 assert response.status_code==200,response.text
 body=response.json()
 assert body["status"]=="BACKTESTED" and body["data_source"]=="USER_PROVIDED"
 assert body["metrics"]["total_trades"]>0 and body["equity_curve"]
def test_api_rejects_futures_options_and_unknown_strategy():
 for asset in ("FUTURES","OPTIONS"):
  response=client.post("/api/v1/trading-intelligence/backtest",json=payload(asset_class=asset))
  assert response.status_code==422
 response=client.post("/api/v1/trading-intelligence/backtest",json=payload(strategy="rl"))
 assert response.status_code==422
def test_api_rejects_short_history_and_extra_fields():
 response=client.post("/api/v1/trading-intelligence/backtest",json=payload(bars0=bars(n=49)))
 assert response.status_code==422
 extra=payload();extra["provider"]="live"
 assert client.post("/api/v1/trading-intelligence/backtest",json=extra).status_code==422
def test_api_requires_timestamp():
 data=payload();data["bars"][-1]["timestamp"]=""
 assert client.post("/api/v1/trading-intelligence/backtest",json=data).status_code==422


@pytest.mark.parametrize("strategy", ["trend_following", "momentum", "mean_reversion", "breakout"])
def test_backtest_entry_decisions_are_invariant_to_unseen_future_bars(strategy):
    # The first 65 bars are identical. Only the later suffix changes sharply.
    # Entry decisions formed before that boundary must not depend on future data.
    original = bars(n=100, slope=0.25)
    altered = [dict(row) for row in original]
    for index in range(65, len(altered)):
        prior = altered[index - 1]["close"]
        close = prior * (0.92 if index % 2 else 1.08)
        altered[index].update(
            open=prior,
            close=close,
            high=max(prior, close) * 1.01,
            low=min(prior, close) * 0.99,
        )

    baseline = run_backtest(payload(strategy=strategy, bars0=original))
    perturbed = run_backtest(payload(strategy=strategy, bars0=altered))
    cutoff = original[64]["timestamp"]

    def pre_cutoff_entries(result):
        return [
            (trade["entry_timestamp"], trade["side"], trade["entry_price"])
            for trade in result["trades"]
            if trade["entry_timestamp"] <= cutoff
        ]

    assert pre_cutoff_entries(baseline) == pre_cutoff_entries(perturbed)


@pytest.mark.parametrize("field", [
    "initial_capital",
    "risk_percent",
    "max_position_percent",
    "transaction_cost_bps",
    "slippage_bps",
])
def test_backtest_api_rejects_boolean_financial_numeric_inputs(field):
    request = payload()
    request[field] = True
    response = client.post("/api/v1/trading-intelligence/backtest", json=request)
    assert response.status_code == 422
    assert "Boolean values are not valid financial numeric inputs." in response.text



def test_backtest_caps_entry_quantity_by_candle_volume_participation():
    raw = bars()
    raw[50]["volume"] = 0.001
    result = run_backtest(payload(bars0=raw, max_volume_participation_percent=10))
    assert result["trades"]
    first = result["trades"][0]
    assert first["quantity"] <= raw[50]["volume"] * 0.10
    assert first["entry_volume_participation_percent"] <= 10
    assert first["entry_bar_volume"] == raw[50]["volume"]


def test_backtest_does_not_enter_when_entry_bar_has_no_volume():
    raw = bars()
    for candle in raw:
        candle["volume"] = 0
    result = run_backtest(payload(bars0=raw, max_volume_participation_percent=10))
    assert result["metrics"]["total_trades"] == 0


def test_backtest_rejects_invalid_volume_participation():
    for value in (0, -1, 100.01, float("inf"), True):
        with pytest.raises((ValueError, TypeError)):
            run_backtest(payload(max_volume_participation_percent=value))


@pytest.mark.parametrize("field", [
 "initial_capital", "risk_percent", "max_position_percent",
 "transaction_cost_bps", "slippage_bps", "max_volume_participation_percent",
])
def test_direct_backtest_rejects_boolean_sizing_settings(field):
 p = payload()
 p[field] = True
 with pytest.raises(ValueError, match=rf"setting {field} must be numeric, not boolean"):
  run_backtest(p)



@pytest.mark.parametrize("bad_symbol", [True, 123, ["ABC"], {"ticker": "ABC"}])
def test_direct_backtest_requires_text_symbol(bad_symbol):
    data = payload()
    data["symbol"] = bad_symbol
    with pytest.raises(ValueError, match="Symbol must be text"):
        run_backtest(data)


@pytest.mark.parametrize("bad_payload", [None, [], "not-a-payload"])
def test_direct_backtest_requires_mapping_payload(bad_payload):
    with pytest.raises(ValueError, match="payload must be a mapping"):
        run_backtest(bad_payload)


@pytest.mark.parametrize("bad_candle", [None, [], "not-a-candle", 42])
def test_direct_backtest_rejects_non_object_candles(bad_candle):
    data = payload()
    data["bars"][-1] = bad_candle
    with pytest.raises(ValueError, match="candle must be an object"):
        run_backtest(data)


def test_direct_backtest_rejects_non_sequence_bars():
    data = payload()
    data["bars"] = {"not": "a candle sequence"}
    with pytest.raises(ValueError, match="bars must be a sequence"):
        run_backtest(data)


@pytest.mark.parametrize("field", [
    "initial_capital", "risk_percent", "max_position_percent",
    "transaction_cost_bps", "slippage_bps", "max_volume_participation_percent",
])
def test_direct_backtest_rejects_integer_overflow_before_float_coercion(field):
    data = payload()
    data[field] = 10 ** 10000
    with pytest.raises(ValueError, match="representable finite numbers"):
        run_backtest(data)


def test_direct_backtest_rejects_ohlcv_integer_overflow():
    data = payload()
    data["bars"][-1]["volume"] = 10 ** 10000
    with pytest.raises(ValueError, match="representable number"):
        run_backtest(data)


def test_backtest_rejects_future_dated_candles():
    raw = bars()
    raw[-1]["timestamp"] = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    with pytest.raises(ValueError, match="future-dated"):
        run_backtest(payload(bars0=raw))
