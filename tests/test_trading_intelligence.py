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

    assert set(markets) == {"EQUITY", "PRIMARY_MARKET", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO", "FUTURES", "OPTIONS"}
    assert markets["INDEX"]["tradable_directly"] is False
    assert markets["PRIMARY_MARKET"]["tradable_directly"] is False
    assert markets["PRIMARY_MARKET"]["instrument_types"] == ["IPO_OFFERING", "NEW_LISTING_ALLOCATION"]
    assert markets["FUTURES"]["contract_metadata_required"] is True
    assert "margin" in " ".join(markets["OPTIONS"]["additional_metadata"]).lower()
    assert "CASH_SHARE" in markets["EQUITY"]["instrument_types"]
    assert "IPO_OFFERING" not in markets["EQUITY"]["instrument_types"]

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
    assert strategies["ipo_new_listing"]["status"] == "implemented_limited"
    assert "official filings" in strategies["ipo_new_listing"]["description"]
    assert "manual verification" in " ".join(strategies["ipo_new_listing"]["prerequisites"])
    assert strategies["options_calendar_diagonal"]["status"] == "implemented_limited"

    for style in styles.values():
        assert set(style["strategy_ids"]).issubset(strategies)
    for strategy in strategies.values():
        assert set(strategy["styles"]).issubset(styles)

    assert "Undefined" in catalog["unresolved_terms"]["EPO"]
    assert catalog["execution_policy"]["live_brokerage_enabled"] is False
    assert catalog["execution_policy"]["scalping_live_execution_enabled"] is False
    assert catalog["execution_policy"]["arbitrage_realtime_enabled"] is False


def _scanner_instrument(symbol, data, timeframe="1d", confirmation_timeframe=None, confirmation_bars=None, sector=None, issuer=None):
    item = {"symbol": symbol, "asset_class": "EQUITY", "timeframe": timeframe, "bars": data}
    if sector is not None:
        item["sector"] = sector
    if issuer is not None:
        item["issuer"] = issuer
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



def test_scanner_portfolio_kill_switch_and_drawdown_gate_abstain_globally():
    instruments = [
        _scanner_instrument("AAA", bars(slope=0.35)),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ]
    switched = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(instruments, kill_switch_active=True),
    ).json()
    assert switched["summary"]["selected_count"] == 0
    assert switched["portfolio_risk_controls"]["status"] == "BLOCKED"
    assert all(item["recommendation"] == "NO_TRADE" for item in switched["candidates"])
    assert all("PORTFOLIO_KILL_SWITCH_ACTIVE" in item["no_trade_reasons"] for item in switched["candidates"])

    drawdown = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            instruments, current_drawdown_percent=8, max_drawdown_percent=8,
        ),
    ).json()
    assert drawdown["summary"]["selected_count"] == 0
    assert "MAX_DRAWDOWN_REACHED" in drawdown["portfolio_risk_controls"]["global_block_reasons"]


def test_scanner_requires_drawdown_state_when_a_drawdown_guard_is_enabled():
    response = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            [
                _scanner_instrument("AAA", bars(slope=0.35)),
                _scanner_instrument("BBB", bars(slope=-0.35)),
            ],
            max_drawdown_percent=10,
        ),
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["summary"]["selected_count"] == 0
    assert "CURRENT_DRAWDOWN_REQUIRED" in result["portfolio_risk_controls"]["global_block_reasons"]


def test_scanner_applies_sector_cap_to_existing_and_candidate_exposure():
    instruments = [
        _scanner_instrument("AAA", bars(slope=0.35), sector="Energy", issuer="Issuer A"),
        _scanner_instrument("BBB", bars(slope=0), sector="Technology", issuer="Issuer B"),
    ]
    payload = _scanner_request(
        instruments,
        max_sector_exposure_percent=25,
        max_issuer_exposure_percent=100,
        existing_exposures=[
            {"symbol": "OLD", "market_value": 24000, "sector": "Energy", "issuer": "Issuer Z"},
        ],
        max_pairwise_correlation=1.0,
    )
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    candidate = next(item for item in result["candidates"] if item["symbol"] == "AAA")
    assert candidate["recommendation"] == "NO_TRADE"
    assert "MAX_SECTOR_EXPOSURE_REACHED" in candidate["no_trade_reasons"]
    assert result["summary"]["concentration_blocked_count"] == 1


def test_scanner_applies_issuer_cap_and_fails_closed_on_missing_issuer_labels():
    instruments = [
        _scanner_instrument("AAA", bars(slope=0.35), sector="Energy", issuer="Issuer A"),
        _scanner_instrument("BBB", bars(slope=0), sector="Technology", issuer="Issuer B"),
    ]
    blocked = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            instruments,
            max_issuer_exposure_percent=25,
            existing_exposures=[{"symbol": "OLD", "market_value": 24000, "sector": "Other", "issuer": "Issuer A"}],
            max_pairwise_correlation=1.0,
        ),
    ).json()
    candidate = next(item for item in blocked["candidates"] if item["symbol"] == "AAA")
    assert candidate["recommendation"] == "NO_TRADE"
    assert "MAX_ISSUER_EXPOSURE_REACHED" in candidate["no_trade_reasons"]

    incomplete = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            instruments,
            max_issuer_exposure_percent=50,
            existing_exposures=[{"symbol": "OLD", "market_value": 1000, "sector": "Energy"}],
        ),
    ).json()
    assert incomplete["summary"]["selected_count"] == 0
    assert "EXISTING_ISSUER_CLASSIFICATION_INCOMPLETE" in incomplete["portfolio_risk_controls"]["global_block_reasons"]


def test_scanner_fails_closed_when_concentration_caps_have_unknown_holdings():
    instruments = [
        _scanner_instrument("AAA", bars(slope=0.35), sector="Energy", issuer="Issuer A"),
        _scanner_instrument("BBB", bars(slope=-0.35), sector="Technology", issuer="Issuer B"),
    ]
    missing_holdings = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(instruments, max_sector_exposure_percent=50),
    ).json()
    assert missing_holdings["summary"]["selected_count"] == 0
    assert "EXISTING_PORTFOLIO_EXPOSURE_REQUIRED" in missing_holdings["portfolio_risk_controls"]["global_block_reasons"]

    missing_classification = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            instruments,
            max_sector_exposure_percent=50,
            existing_exposures=[{"symbol": "OLD", "market_value": 1000, "issuer": "Issuer Z"}],
        ),
    ).json()
    assert missing_classification["summary"]["selected_count"] == 0
    assert "EXISTING_SECTOR_CLASSIFICATION_INCOMPLETE" in missing_classification["portfolio_risk_controls"]["global_block_reasons"]


def test_scanner_concentration_caps_require_candidate_classification():
    response = scanner_client.post(
        "/api/v1/trading-intelligence/scan",
        json=_scanner_request(
            [
                _scanner_instrument("AAA", bars(slope=0.35)),
                _scanner_instrument("BBB", bars(slope=-0.35), sector="Technology"),
            ],
            max_sector_exposure_percent=50,
            existing_exposures=[],
            max_pairwise_correlation=1.0,
        ),
    )
    assert response.status_code == 200, response.text
    result = response.json()
    candidate = next(item for item in result["candidates"] if item["symbol"] == "AAA")
    assert candidate["recommendation"] == "NO_TRADE"
    assert "CANDIDATE_SECTOR_CLASSIFICATION_REQUIRED" in candidate["no_trade_reasons"]

def test_two_venue_depth_api_uses_server_clock_and_requires_timestamps():
    observed = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "max_quote_age_seconds": 5,
        "max_quote_skew_seconds": 1,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "DEPTH_COMPLETE"
    assert result["status"] == "RESEARCH_ONLY"
    assert result["data_source"] == "CALLER_SUPPLIED_UNVERIFIED_ORDER_BOOK"
    assert result["instrument"] == "BTC-USD"
    assert (result["buy_venue"], result["sell_venue"]) == ("venue-a", "venue-b")
    assert result["live_market_data"] is False
    assert result["broker_execution"] is False


def test_two_venue_depth_api_rejects_client_backdated_evaluation_clock():
    observed = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "max_quote_age_seconds": 5,
    }
    payload["now"] = observed
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422


def test_two_venue_depth_api_abstains_on_future_timestamp_and_cost_erased_edge():
    future = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": future,
        "sell_observed_at": future,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "NO_TRADE"
    assert response.json()["reason"] == "QUOTE_TIMESTAMP_IN_FUTURE"

    observed = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    payload.update({
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "buy_fee_bps": 100,
        "sell_fee_bps": 100,
        "slippage_bps": 100,
    })
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "NO_TRADE"
    assert response.json()["reason"] == "NET_EDGE_BELOW_MINIMUM"


def test_two_venue_depth_api_rejects_boolean_and_missing_quote_inputs():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": True,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422
    payload["quantity"] = 1
    payload.pop("buy_observed_at")
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422



def test_two_venue_depth_api_rejects_same_venue_pair():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "Venue-A",
        "sell_venue": "venue-a",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422


def test_two_venue_depth_reports_leg_specific_quote_currency_pnl():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 2,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "buy_fee_bps": 10,
        "sell_fee_bps": 20,
        "slippage_bps": 5,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["buy_notional"] == 200
    assert result["sell_notional"] == 202
    assert result["gross_pnl_quote"] == 2
    assert result["estimated_buy_fee_quote"] == 0.2
    assert result["estimated_sell_fee_quote"] == 0.404
    assert result["estimated_slippage_quote"] == 0.1
    assert result["estimated_net_pnl_quote"] == pytest.approx(1.296)
    assert result["pnl_quote_currency"] == "UNSPECIFIED_CALLER_INSTRUMENT_QUOTE"
    assert result["decision"] == "DEPTH_COMPLETE"


def test_two_venue_depth_does_not_report_pnl_for_incomplete_depth():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 1}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 2,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "ORDER_BOOK_DEPTH_INSUFFICIENT"
    for field in (
        "buy_notional", "sell_notional", "gross_pnl_quote",
        "estimated_buy_fee_quote", "estimated_sell_fee_quote",
        "estimated_slippage_quote", "estimated_net_pnl_quote",
    ):
        assert result[field] is None


def _two_venue_depth_payload(**changes):
    payload = {
        "buy_asks": [{"price": 100, "size": 2}],
        "sell_bids": [{"price": 101, "size": 2}],
        "quantity": 1,
        "buy_fee_bps": 2,
        "sell_fee_bps": 2,
        "slippage_bps": 1,
        "minimum_net_edge_bps": 1,
        "instrument": "BTC/USDT",
        "buy_venue": "Venue A",
        "sell_venue": "Venue B",
        "buy_observed_at": datetime.now(timezone.utc).isoformat(),
        "sell_observed_at": datetime.now(timezone.utc).isoformat(),
    }
    payload.update(changes)
    return payload


def test_two_venue_depth_api_trims_identifiers_before_audit_response():
    response = client.post(
        "/api/v1/trading-intelligence/arbitrage/two-venue-depth",
        json=_two_venue_depth_payload(
            instrument="  BTC/USDT  ",
            buy_venue="  Venue A ",
            sell_venue=" Venue B  ",
        ),
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["instrument"] == "BTC/USDT"
    assert result["buy_venue"] == "Venue A"
    assert result["sell_venue"] == "Venue B"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("instrument", "   "),
        ("buy_venue", "\t"),
        ("sell_venue", "Venue\nB"),
        ("instrument", "BTC\u0085USD"),
        ("buy_venue", "Venue\u202eA"),
        ("sell_venue", "Venue\u2028B"),
    ],
)
def test_two_venue_depth_api_rejects_blank_or_control_character_identifiers(field, value):
    response = client.post(
        "/api/v1/trading-intelligence/arbitrage/two-venue-depth",
        json=_two_venue_depth_payload(**{field: value}),
    )
    assert response.status_code == 422


def test_two_venue_depth_api_rejects_venue_identity_after_whitespace_normalization():
    response = client.post(
        "/api/v1/trading-intelligence/arbitrage/two-venue-depth",
        json=_two_venue_depth_payload(
            buy_venue="  Venue A ",
            sell_venue="venue a  ",
        ),
    )
    assert response.status_code == 422


def test_two_venue_depth_api_canonicalizes_unicode_identifiers_to_nfc():
    decomposed = "Cafe\u0301"
    response = client.post(
        "/api/v1/trading-intelligence/arbitrage/two-venue-depth",
        json=_two_venue_depth_payload(instrument=decomposed),
    )
    assert response.status_code == 200, response.text
    # NFC composes the final e + combining acute accent into U+00E9.
    assert response.json()["instrument"] == "Café"


def test_two_venue_depth_api_detects_same_venue_after_unicode_canonicalization():
    response = client.post(
        "/api/v1/trading-intelligence/arbitrage/two-venue-depth",
        json=_two_venue_depth_payload(
            buy_venue="Café",
            sell_venue="Cafe\u0301",
        ),
    )
    assert response.status_code == 422


def _suitability_candidate(strategy_id, *, edge=100, fee=5, slippage=5, risk_required=10,
                           risk_available=20, observed_at=None, required_metadata=None,
                           available_metadata=None, event_required=False, event_available=False):
    return {
        "strategy_id": strategy_id,
        "observed_at": observed_at or datetime.now(timezone.utc).isoformat(),
        "gross_edge_bps": edge,
        "fee_bps": fee,
        "slippage_bps": slippage,
        "risk_required": risk_required,
        "risk_available": risk_available,
        "required_metadata": required_metadata or [],
        "available_metadata": available_metadata or [],
        "event_context_required": event_required,
        "event_context_available": event_available,
        "event_context_observed_at": datetime.now(timezone.utc).isoformat() if event_required and event_available else None,
        "minimum_net_edge_bps": 0,
    }


def test_suitability_compare_ranks_only_candidates_passing_all_gates():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [
            _suitability_candidate("trend", edge=90),
            _suitability_candidate("breakout", edge=120, fee=10, slippage=10),
            _suitability_candidate("event", edge=500, event_required=True, event_available=False),
        ]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recommendation"] == "RESEARCH_CANDIDATE"
    assert [item["strategy_id"] for item in body["ranked_candidates"]] == ["breakout", "trend"]
    assert body["abstentions"][0]["strategy_id"] == "event"
    assert body["abstentions"][0]["recommendation"] == "NO_TRADE"
    assert body["live_market_data"] is False
    assert body["broker_execution"] is False


def test_suitability_compare_returns_no_trade_when_all_candidates_fail():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [
            _suitability_candidate("stale", observed_at=(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()),
            _suitability_candidate("costly", edge=10, fee=10),
        ]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recommendation"] == "NO_TRADE"
    assert body["ranked_candidates"] == []
    assert {item["strategy_id"] for item in body["abstentions"]} == {"stale", "costly"}


def test_suitability_compare_rejects_duplicate_strategy_ids_case_insensitively():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/compare",
        json={"candidates": [
            _suitability_candidate("Trend"),
            _suitability_candidate("trend"),
        ]},
    )
    assert response.status_code == 422


def test_two_venue_depth_api_applies_ancillary_cost_reserve_to_edge_and_pnl():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 2,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "other_cost_bps": 25,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["estimated_other_cost_quote"] == 0.5
    assert result["estimated_net_pnl_quote"] == pytest.approx(1.5)
    assert result["net_edge_bps"] == pytest.approx(75)
    assert result["cost_assumptions"]["other_cost_bps_on_buy_notional"] == 25


def test_two_venue_depth_api_abstains_when_ancillary_costs_consume_edge():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 100.5, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "other_cost_bps": 60,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["decision"] == "NO_TRADE"
    assert response.json()["reason"] == "NET_EDGE_BELOW_MINIMUM"


def test_two_venue_depth_api_rejects_boolean_ancillary_cost():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "other_cost_bps": True,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422


def test_two_venue_depth_api_breaks_out_funding_borrow_tax_and_transfer_reserves():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 5}],
        "sell_bids": [{"price": 101, "size": 5}],
        "quantity": 2,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "funding_cost_bps": 10,
        "borrow_cost_bps": 5,
        "tax_cost_bps": 10,
        "transfer_cost_bps": 5,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["cost_assumptions"]["combined_ancillary_cost_bps"] == 30
    assert result["estimated_funding_cost_quote"] == pytest.approx(0.2)
    assert result["estimated_borrow_cost_quote"] == pytest.approx(0.1)
    assert result["estimated_tax_cost_quote"] == pytest.approx(0.2)
    assert result["estimated_transfer_cost_quote"] == pytest.approx(0.1)
    assert result["estimated_net_pnl_quote"] == pytest.approx(1.4)


def test_two_venue_depth_rejects_combined_ancillary_cost_over_10000_bps():
    observed = datetime.now(timezone.utc).isoformat()
    payload = {
        "buy_asks": [{"price": 100, "size": 2}],
        "sell_bids": [{"price": 101, "size": 2}],
        "quantity": 1,
        "instrument": "BTC-USD",
        "buy_venue": "venue-a",
        "sell_venue": "venue-b",
        "buy_observed_at": observed,
        "sell_observed_at": observed,
        "funding_cost_bps": 5000,
        "borrow_cost_bps": 5001,
    }
    response = client.post("/api/v1/trading-intelligence/arbitrage/two-venue-depth", json=payload)
    assert response.status_code == 422


def test_market_data_import_endpoint_persists_idempotently_and_reloads(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    payload = {
        "symbol": "nifty",
        "asset_class": "INDEX",
        "timeframe": "1d",
        "source_name": "nifty-history.csv",
        "bars": bars(),
    }
    first = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["status"] == "STORED"
    assert body["dataset"]["symbol"] == "NIFTY"
    assert body["dataset"]["live_data"] is False

    duplicate = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["status"] == "ALREADY_EXISTS"
    assert duplicate.json()["duplicate"] is True

    listed = client.get("/api/v1/trading-intelligence/market-data/datasets?symbol=nifty")
    assert listed.status_code == 200
    assert len(listed.json()["datasets"]) == 1
    dataset_id = body["dataset"]["dataset_id"]

    loaded = client.get(f"/api/v1/trading-intelligence/market-data/datasets/{dataset_id}")
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["checksum_verified"] is True
    assert len(loaded.json()["bars"]) == 80
    assert loaded.json()["live_data"] is False


def test_market_data_import_rejects_missing_or_naive_timestamps(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    payload = {
        "symbol": "NIFTY",
        "asset_class": "INDEX",
        "timeframe": "1d",
        "source_name": "missing-time.csv",
        "bars": bars(),
    }
    payload["bars"][0].pop("timestamp")
    response = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert response.status_code == 422

    payload["bars"] = bars()
    payload["bars"][0]["timestamp"] = "2026-01-01T00:00:00"
    response = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert response.status_code == 422


def test_market_data_import_rejects_out_of_order_and_ohlc_invalid_bars(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    payload = {
        "symbol": "NIFTY",
        "asset_class": "INDEX",
        "timeframe": "1d",
        "source_name": "invalid.csv",
        "bars": bars(),
    }
    payload["bars"][5], payload["bars"][6] = payload["bars"][6], payload["bars"][5]
    response = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert response.status_code == 422

    payload["bars"] = bars()
    payload["bars"][0]["high"] = payload["bars"][0]["low"] - 1
    response = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert response.status_code == 422


def test_market_data_import_rejects_boolean_prices_and_volume(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    for field in ("open", "high", "low", "close", "volume"):
        payload = {
            "symbol": "NIFTY", "asset_class": "INDEX", "timeframe": "1d",
            "source_name": "boolean.csv", "bars": bars(),
        }
        payload["bars"][0][field] = True
        response = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
        assert response.status_code == 422, (field, response.text)


def test_market_data_dataset_api_rejects_checksum_tampering(tmp_path, monkeypatch):
    import sqlite3

    db_path = tmp_path / "market.sqlite3"
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(db_path))
    payload = {
        "symbol": "NIFTY",
        "asset_class": "INDEX",
        "timeframe": "1d",
        "source_name": "tamper-check.csv",
        "bars": bars(),
    }
    imported = client.post("/api/v1/trading-intelligence/market-data/import", json=payload)
    assert imported.status_code == 200, imported.text
    dataset_id = imported.json()["dataset"]["dataset_id"]

    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE market_data_bars SET volume = volume + 1 WHERE dataset_id = ? AND bar_index = 0",
            (dataset_id,),
        )

    response = client.get(f"/api/v1/trading-intelligence/market-data/datasets/{dataset_id}")
    assert response.status_code == 409
    assert "checksum" in response.text.lower()


def test_market_data_dataset_not_found_and_invalid_identifier(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    assert client.get("/api/v1/trading-intelligence/market-data/datasets/" + "a" * 64).status_code == 404
    assert client.get("/api/v1/trading-intelligence/market-data/datasets/not-a-hash").status_code == 422


def test_market_data_import_rejects_unknown_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_MARKET_DATA_DB", str(tmp_path / "market.sqlite3"))
    payload = {
        "symbol": "NIFTY", "asset_class": "INDEX", "timeframe": "1d",
        "source_name": "nifty.csv", "bars": bars(), "live": True,
    }
    assert client.post("/api/v1/trading-intelligence/market-data/import", json=payload).status_code == 422


def test_analysis_api_rejects_malformed_ohlc_candle_before_engine():
    data = request()
    data["bars"][-1]["high"] = data["bars"][-1]["low"] - 1
    response = client.post("/api/v1/trading-intelligence/analyze", json=data)
    assert response.status_code == 422
    assert "OHLC range" in response.text


def test_scanner_kill_switch_requires_json_boolean():
    instruments = [
        _scanner_instrument("AAA", bars(slope=0.35)),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ]
    for invalid in ("false", "true", "yes", 0, 1):
        payload = _scanner_request(instruments, kill_switch_active=invalid)
        response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
        assert response.status_code == 422, (invalid, response.text)

    payload = _scanner_request(instruments, kill_switch_active=True)
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "NO_TRADE"
    assert result["portfolio_risk_controls"]["kill_switch_active"] is True
    assert "PORTFOLIO_KILL_SWITCH_ACTIVE" in result["portfolio_risk_controls"]["global_block_reasons"]
    assert result["summary"]["selected_count"] == 0

@pytest.mark.parametrize("invalid_kill_switch", ["false", "true", "yes", 0, 1, None])
def test_scanner_kill_switch_requires_a_real_boolean(invalid_kill_switch):
    payload = _scanner_request([
        _scanner_instrument("AAA", bars(slope=0.35)),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ], kill_switch_active=invalid_kill_switch)
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
    assert response.status_code == 422


def test_scanner_accepts_explicit_boolean_false_for_kill_switch():
    payload = _scanner_request([
        _scanner_instrument("AAA", bars(slope=0.35)),
        _scanner_instrument("BBB", bars(slope=-0.35)),
    ], kill_switch_active=False)
    response = scanner_client.post("/api/v1/trading-intelligence/scan", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["portfolio_risk_controls"]["status"] != "BLOCKED"



@pytest.mark.parametrize("field", ["event_context_required", "event_context_available"])
@pytest.mark.parametrize("invalid_value", ["false", "true", "yes", 0, 1, None])
def test_suitability_event_evidence_flags_require_json_booleans(field, invalid_value):
    candidate = _suitability_candidate("event")
    candidate[field] = invalid_value
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=candidate,
    )
    assert response.status_code == 422, (field, invalid_value, response.text)


@pytest.mark.parametrize(
    ("required", "available", "expected"),
    [(False, False, "TRADE_CANDIDATE"), (True, False, "NO_TRADE"), (True, True, "TRADE_CANDIDATE")],
)
def test_suitability_event_evidence_accepts_explicit_boolean_values(required, available, expected):
    candidate = _suitability_candidate(
        "event", event_required=required, event_available=available
    )
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=candidate,
    )
    assert response.status_code == 200, response.text
    assert response.json()["recommendation"] == expected



def test_suitability_rejects_available_event_context_without_timestamp():
    candidate = _suitability_candidate("event", event_required=True, event_available=True)
    candidate.pop("event_context_observed_at")
    response = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=candidate)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("age_seconds", [901, -31])
def test_suitability_event_context_stale_or_future_abstains(age_seconds):
    candidate = _suitability_candidate("event", event_required=True, event_available=True)
    candidate["event_context_observed_at"] = (
        datetime.now(timezone.utc) - timedelta(seconds=age_seconds)
    ).isoformat()
    response = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=candidate)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recommendation"] == "NO_TRADE"
    assert body["event_context_evidence"]["fresh"] is False
    assert body["event_context_evidence"]["source_authenticated"] is False


def test_suitability_event_context_freshness_limit_is_bounded():
    candidate = _suitability_candidate("event", event_required=True, event_available=True)
    candidate["max_event_context_age_seconds"] = 86401
    response = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=candidate)
    assert response.status_code == 422, response.text
