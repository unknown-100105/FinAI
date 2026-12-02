from datetime import datetime,timedelta,timezone
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.main import app
from app.trading_intelligence_api import router as trading_intelligence_router
from trading_intelligence.engine import MIN_HISTORY,analyze_market
client=TestClient(app)
scanner_app=FastAPI()
scanner_app.include_router(trading_intelligence_router)
scanner_client=TestClient(scanner_app)
def bars(n=80,slope=.25,start=None):
 now=start or datetime.now(timezone.utc);result=[];prev=100.
 for i in range(n):
  close=100+slope*i+.25*((i%7)-3);opening=prev
  result.append({"open":opening,"high":max(opening,close)+.6,"low":min(opening,close)-.6,"close":close,"volume":1000+i*10,"timestamp":(now-timedelta(days=n-i)).isoformat()})
  prev=close
 return result
def request(**changes):
 data={"symbol":"NIFTY","asset_class":"INDEX","timeframe":"1d","source":"user_provided","account_equity":100000,"risk_percent":1,"max_position_percent":20,"transaction_cost_bps":10,"slippage_bps":15,"bars":bars()}
 data.update(changes);return data
def test_catalog_distinguishes_active_and_deferred():
 result=client.get("/api/v1/trading-intelligence/strategies");assert result.status_code==200
 items=result.json()["strategies"]
 assert {x["id"] for x in items if x["status"]=="implemented"}=={"trend_following","momentum","mean_reversion","breakout"}
 assert any(x["status"]=="provider_required" for x in items) and any(x["status"]=="research_only" for x in items)
 assert next(x for x in items if x["id"]=="options_multileg")["status"]=="implemented_limited"
def test_fresh_candles_get_screen_and_capped_risk_size():
 response=client.post("/api/v1/trading-intelligence/analyze",json=request());assert response.status_code==200,response.text
 result=response.json()
 assert result["live_data"] is False and result["data_source"]=="USER_PROVIDED"
 assert result["recommendation"] in {"LONG","SHORT"}
 assert result["selected_strategy_id"] in {"trend_following","momentum","mean_reversion","breakout"}
 assert result["confidence_semantics"].startswith("heuristic")
 assert result["risk_sizing"]["position_notional"]<=20000.01 and result["risk_sizing"]["estimated_risk"]<=1000.01
 assert result["risk_sizing"]["quantity"]>0
def test_missing_timestamp_abstains_and_still_calculates():
 data=bars()
 for row in data:row.pop("timestamp")
 result=analyze_market(request(bars=data))
 assert result["recommendation"]=="NO_TRADE" and "DATA_FRESHNESS_UNKNOWN" in result["no_trade_reasons"]
 assert result["indicators"]["ema50"] is not None
def test_short_history_abstains():
 result=analyze_market(request(bars=bars(MIN_HISTORY-1)))
 assert result["recommendation"]=="NO_TRADE" and "INSUFFICIENT_HISTORY" in result["no_trade_reasons"]
def test_stale_history_abstains():
 result=analyze_market(request(bars=bars(start=datetime.now(timezone.utc)-timedelta(days=30))))
 assert result["data_quality"]["status"]=="STALE" and "STALE_DATA" in result["no_trade_reasons"]
def test_future_timestamp_abstains():
 data=bars();data[-1]["timestamp"]=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
 result=analyze_market(request(bars=data))
 assert result["data_quality"]["status"]=="FUTURE" and "FUTURE_DATA" in result["no_trade_reasons"]
def test_costs_can_gate_signal():
 result=analyze_market(request(transaction_cost_bps=1000,slippage_bps=1500))
 assert result["recommendation"]=="NO_TRADE" and "COSTS_OVERWHELM_SIGNAL_PROXY" in result["no_trade_reasons"]
def test_options_contracts_abstain():
 result=analyze_market(request(asset_class="OPTIONS"))
 assert result["recommendation"]=="NO_TRADE" and "OPTION_CONTRACT_METADATA_REQUIRED" in result["no_trade_reasons"]
def test_ohlc_inconsistency_rejected():
 data=bars();data[-1]["high"]=data[-1]["low"]-1
 with pytest.raises(ValueError,match="OHLC range"):analyze_market(request(bars=data))
def test_timestamp_sorting_rejected():
 data=bars();data[-2],data[-1]=data[-1],data[-2]
 with pytest.raises(ValueError,match="strictly chronological"):analyze_market(request(bars=data))
def test_naive_timestamp_rejected():
 data=bars();data[-1]["timestamp"]=datetime.now().isoformat()
 with pytest.raises(ValueError,match="timezone-aware"):analyze_market(request(bars=data))
def test_status_disclaims_live_market_and_execution():
 result=client.get("/api/v1/trading-intelligence/status")
 assert result.status_code==200 and result.json()["live_market_data"] is False and result.json()["broker_execution"] is False
def test_extra_request_fields_rejected():
 data=request();data["unexpected"]="no"
 assert client.post("/api/v1/trading-intelligence/analyze",json=data).status_code==422

def test_position_cap_can_reduce_size_to_zero_and_abstain():
 data=bars()
 for row in data:
  for key in ("open","high","low","close"):row[key]=row[key]*1000000
 result=analyze_market(request(account_equity=.001,bars=data))
 assert result["recommendation"]=="NO_TRADE"
 assert "POSITION_SIZE_ZERO_AFTER_CAP" in result["no_trade_reasons"]
 assert result["risk_sizing"] is None

def test_futures_contract_size_and_margin_are_required():
 result=analyze_market(request(asset_class="FUTURES"))
 assert result["recommendation"]=="NO_TRADE"
 assert "FUTURES_CONTRACT_METADATA_REQUIRED" in result["no_trade_reasons"]


def test_market_strategy_catalog_covers_supported_and_deferred_domains():
    response = client.get("/api/v1/trading-intelligence/catalog")
    assert response.status_code == 200
    catalog = response.json()
    markets = {item["id"]: item for item in catalog["market_taxonomy"]}
    strategies = {item["id"]: item for item in catalog["strategies"]}
    styles = {item["id"]: item for item in catalog["trading_styles"]}

    assert set(markets) == {"EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO", "FUTURES", "OPTIONS"}
    assert markets["INDEX"]["tradable_directly"] is False
    assert markets["FUTURES"]["contract_metadata_required"] is True
    assert "margin" in " ".join(markets["OPTIONS"]["additional_metadata"]).lower()
    assert "IPO_NEW_LISTING" in markets["EQUITY"]["instrument_types"]

    for strategy in strategies.values():
        assert strategy["status"] in catalog["status_definitions"]
        assert strategy["asset_classes"]
        assert set(strategy["asset_classes"]).issubset(markets)
        assert strategy["prerequisites"] and strategy["risk_disclosure"]

    assert strategies["trend_following"]["status"] == "implemented"
    assert strategies["options_multileg"]["status"] == "implemented_limited"
    assert strategies["scalping"]["status"] == "research_only"
    assert strategies["pairs_statistical_arbitrage"]["status"] == "research_only"
    assert strategies["cross_exchange_arbitrage"]["status"] == "provider_required"
    assert strategies["basis_calendar_funding"]["status"] == "provider_required"
    assert strategies["event_driven"]["status"] == "provider_required"
    assert strategies["ipo_new_listing"]["status"] == "provider_required"
    assert strategies["options_calendar_diagonal"]["status"] == "implemented_limited"

    for style in styles.values():
        assert set(style["strategy_ids"]).issubset(strategies)
    for strategy in strategies.values():
        assert set(strategy["styles"]).issubset(styles)

    assert "Undefined" in catalog["unresolved_terms"]["EPO"]
    assert catalog["execution_policy"]["live_brokerage_enabled"] is False
    assert catalog["execution_policy"]["scalping_live_execution_enabled"] is False
    assert catalog["execution_policy"]["arbitrage_realtime_enabled"] is False


def _scanner_instrument(symbol, data, timeframe="1d", confirmation_timeframe=None, confirmation_bars=None):
    item = {"symbol": symbol, "asset_class": "EQUITY", "timeframe": timeframe, "bars": data}
    if confirmation_timeframe is not None:
        item["confirmation_timeframe"] = confirmation_timeframe
        item["confirmation_bars"] = confirmation_bars
    return item


def _scanner_request(instruments, **changes):
    data = {
        "source": "user_provided",
        "account_equity": 100000,
        "risk_percent": 1,
        "max_position_percent": 20,
        "transaction_cost_bps": 10,
        "slippage_bps": 15,
        "max_active_positions": 3,
        "max_pairwise_correlation": 0.90,
        "instruments": instruments,
    }
    data.update(changes)
    return data


def test_multi_market_scanner_returns_ranked_candidates_and_keyless_context():
    payload = _scanner_request([
        _scanner_instrument("AAA", bars(slope=0.35)),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ], max_pairwise_correlation=0.99)
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["live_data"] is False and result["broker_execution"] is False
    assert result["data_source"] == "USER_PROVIDED"
    assert result["summary"]["universe_size"] == 2
    assert result["recommendation"] in {"CANDIDATES_SELECTED", "NO_TRADE"}
    assert result["context_availability"]["event_news"].startswith("UNAVAILABLE")
    assert result["context_availability"]["existing_portfolio_exposure"].startswith("NOT_SUPPLIED")
    assert all(item["score_semantics"].startswith("heuristic") for item in result["candidates"])


def test_scanner_allocates_one_shared_risk_budget_across_selected_positions():
    payload = _scanner_request([
        _scanner_instrument("UP", bars(slope=0.35)),
        _scanner_instrument("DOWN", bars(slope=-0.35)),
    ], max_pairwise_correlation=0.99)
    result = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload).json()
    selected = [item for item in result["candidates"] if item["portfolio_selection"]["status"] == "SELECTED"]
    assert len(selected) == result["summary"]["selected_count"]
    assert len(selected) >= 1
    assert sum(item["risk_sizing"]["risk_percent_of_equity"] for item in selected) <= 1.0001
    assert sum(item["risk_sizing"]["position_notional"] for item in selected) <= 20000.01


def test_scanner_blocks_duplicate_and_highly_correlated_symbols():
    duplicate = _scanner_request([
        _scanner_instrument("SAME", bars()),
        _scanner_instrument("same", bars()),
    ])
    assert scanner_client.post("/api/v1/trading-intelligence/scan", json=duplicate).status_code == 422

    common_start = datetime.now(timezone.utc)
    correlated = _scanner_request([
        _scanner_instrument("AAA", bars(start=common_start)),
        _scanner_instrument("BBB", bars(start=common_start)),
    ], max_pairwise_correlation=0.80)
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=correlated)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["summary"]["selected_count"] == 1
    blocked = next(item for item in result["candidates"] if item["portfolio_selection"]["status"] == "BLOCKED")
    assert blocked["recommendation"] == "NO_TRADE"
    assert "HIGH_POSITIVE_CORRELATION" in blocked["no_trade_reasons"]


def test_scanner_requires_higher_timeframe_directional_confirmation_when_requested():
    conflict = _scanner_request([
        _scanner_instrument("AAA", bars(slope=0.35), "1d", "1w", bars(slope=-0.35)),
        _scanner_instrument("ZZZ", bars(slope=0))
    ])
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=conflict)
    assert response.status_code == 200, response.text
    candidate = response.json()["candidates"][0]
    assert candidate["recommendation"] == "NO_TRADE"
    assert candidate["multi_timeframe_confirmation"]["status"] == "CONFLICT"
    assert "HIGHER_TIMEFRAME_CONFLICT" in candidate["no_trade_reasons"]

    invalid = _scanner_request([
        _scanner_instrument("AAA", bars(), "1d", "4h", bars()),
        _scanner_instrument("ZZZ", bars(slope=0))
    ])
    assert scanner_client.post("/api/v1/trading-intelligence/scan", json=invalid).status_code == 422


def test_scanner_enforces_active_position_limit_and_abstains_without_fresh_data():
    limited = _scanner_request([
        _scanner_instrument("AAA", bars()),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ], max_active_positions=1, max_pairwise_correlation=1.0)
    result = scanner_client.post("/api/v1/trading-intelligence/scan", json=limited).json()
    assert result["summary"]["selected_count"] <= 1

    stale = bars(start=datetime.now(timezone.utc) - timedelta(days=30))
    no_trade = _scanner_request([
        _scanner_instrument("OLD", stale),
        _scanner_instrument("FLAT", bars(slope=0)),
    ])
    result = scanner_client.post("/api/v1/trading-intelligence/scan", json=no_trade).json()
    old = next(item for item in result["candidates"] if item["symbol"] == "OLD")
    assert old["recommendation"] == "NO_TRADE"
    assert "STALE_DATA" in old["no_trade_reasons"]


def test_scanner_rejects_unknown_fields_and_invalid_confirmation_pair():
    payload = _scanner_request([
        _scanner_instrument("AAA", bars()),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ])
    payload["unexpected"] = True
    assert scanner_client.post("/api/v1/trading-intelligence/scan", json=payload).status_code == 422
    invalid = _scanner_request([
        _scanner_instrument("AAA", bars(), "1d", "1w", None),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ])
    assert scanner_client.post("/api/v1/trading-intelligence/scan", json=invalid).status_code == 422
