from datetime import datetime,timedelta,timezone
import pytest
from fastapi.testclient import TestClient
from app.main import app
from trading_intelligence.engine import MIN_HISTORY,analyze_market
client=TestClient(app)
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
