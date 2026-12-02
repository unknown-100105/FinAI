"""Deterministic technical-strategy screening on supplied OHLCV candles only."""
from __future__ import annotations
from datetime import datetime,timezone
from math import isfinite,log
from statistics import mean,stdev
from typing import Any,Mapping,Sequence

MIN_HISTORY=50
TIMEFRAMES={"1m":(60,300),"5m":(300,1500),"15m":(900,4500),"1h":(3600,18000),"4h":(14400,72000),"1d":(86400,604800),"1w":(604800,1814400),"1mo":(2592000,7776000)}
STRATEGIES=[
 {"id":"trend_following","name":"Trend following","status":"implemented","description":"EMA20/EMA50 alignment and price confirmation.","requirements":["50+ candles","fresh timestamped OHLCV"]},
 {"id":"momentum","name":"Momentum","status":"implemented","description":"20-bar directional return screen.","requirements":["50+ candles","fresh timestamped OHLCV"]},
 {"id":"mean_reversion","name":"Mean reversion","status":"implemented","description":"20-close z-score contrarian screen.","requirements":["50+ candles","fresh timestamped OHLCV"]},
 {"id":"breakout","name":"Breakout","status":"implemented","description":"Close outside preceding 20-bar high/low range.","requirements":["50+ candles","fresh timestamped OHLCV"]},
 {"id":"pairs_statistical_arbitrage","name":"Pairs / statistical arbitrage","status":"research_only","description":"Calibration-only OLS/AR(1), Engle-Granger residual ADF gate, beta sensitivity and paired holdout simulation are available; execution realism remains incomplete.","requirements":["two synchronized instruments","fixed calibration and holdout windows","Engle-Granger p-value below 0.05","stable hedge-ratio sensitivity","verified borrow, margin and venue costs before real-world use"]},
 {"id":"cross_exchange_arbitrage","name":"Cross-exchange arbitrage","status":"provider_required","description":"Needs synchronized executable quotes, fees and settlement constraints.","requirements":["multi-venue quotes","execution metadata"]},
 {"id":"basis_calendar_funding","name":"Basis/calendar/funding arbitrage","status":"provider_required","description":"Needs contract calendars, funding, carry, expiry and executable prices.","requirements":["contract metadata","live market data","cost/funding inputs"]},
 {"id":"market_neutral","name":"Market-neutral","status":"research_only","description":"Needs validated factor/hedge estimates and portfolio constraints.","requirements":["hedge model","exposure and borrow assumptions"]},
 {"id":"event_driven","name":"Event-driven","status":"provider_required","description":"Needs verified news/event/calendar inputs.","requirements":["source-verified event feed","timestamps and impact model"]},
 {"id":"options_multileg","name":"Options/multi-leg strategies","status":"implemented_limited","description":"Dedicated Options Lab supports same-expiry European BSM values, theoretical Greeks and expiry payoff; contract and settlement controls remain limited.","requirements":["user-supplied spot, expiry, volatility and multiplier","European exercise assumption","margin, assignment, taxes and settlement verification remain external"]},
 {"id":"scalping","name":"Scalping","status":"research_only","description":"Not enabled pending microstructure and execution validation.","requirements":["order-book data","latency model","validated costs"]},
]

def _timestamp(raw:Any)->datetime:
 if not isinstance(raw,str) or not raw.strip(): raise ValueError("Every candle needs a timezone-aware ISO-8601 timestamp.")
 try: value=datetime.fromisoformat(raw.strip().replace("Z","+00:00"))
 except ValueError: raise ValueError("Candle timestamp must be valid ISO-8601.") from None
 if value.tzinfo is None or value.utcoffset() is None: raise ValueError("Candle timestamps must be timezone-aware and include a UTC offset.")
 return value.astimezone(timezone.utc)
def _ema(v:Sequence[float],p:int)->float|None:
 if len(v)<p:return None
 result=mean(v[:p]);a=2/(p+1)
 for x in v[p:]:result=a*x+(1-a)*result
 return result
def _rsi(v:Sequence[float],p:int=14)->float|None:
 if len(v)<=p:return None
 d=[v[i]-v[i-1] for i in range(1,len(v))]
 gains=[max(x,0) for x in d[-p:]];losses=[max(-x,0) for x in d[-p:]]
 ag,al=mean(gains),mean(losses)
 if al==0:return 100.0 if ag>0 else 50.0
 return 100-100/(1+ag/al)
def _atr(b:Sequence[Mapping[str,Any]],p:int=14)->float|None:
 if len(b)<=p:return None
 tr=[]
 for i in range(1,len(b)):
  c,prev=b[i],float(b[i-1]["close"])
  tr.append(max(c["high"]-c["low"],abs(c["high"]-prev),abs(c["low"]-prev)))
 return mean(tr[-p:])
def _z(v:Sequence[float])->float|None:
 s=v[-20:]
 if len(s)<20:return None
 sd=stdev(s)
 return 0.0 if sd==0 else (s[-1]-mean(s))/sd
def _candidate(sid:str,name:str,side:str,score:float,reason:str)->dict[str,Any]:
 return {"strategy_id":sid,"strategy":name,"side":side,"score":round(min(.95,max(0,score)),4),"score_semantics":"heuristic ranking score; not a probability","rationale":reason}
def _floor(v:float)->float:return int(v*1_000_000)/1_000_000

def analyze_market(payload:Mapping[str,Any],now:datetime|None=None)->dict[str,Any]:
 bars=payload.get("bars") or [];symbol=str(payload.get("symbol","")).strip().upper()
 asset=str(payload.get("asset_class","EQUITY")).upper();tf=str(payload.get("timeframe","1d"));source=payload.get("source","user_provided")
 if tf not in TIMEFRAMES:raise ValueError("Unsupported timeframe.")
 interval,stale_limit=TIMEFRAMES[tf]
 if not symbol or len(symbol)>24:raise ValueError("Symbol must contain 1–24 characters.")
 rows=[];stamps=[];stamp_issues=[]
 for i,c in enumerate(bars):
  r={}
  for k in ("open","high","low","close","volume"):
   try:x=float(c[k])
   except (KeyError,TypeError,ValueError):raise ValueError(f"Candle {i+1}: {k} must be numeric.") from None
   if not isfinite(x):raise ValueError(f"Candle {i+1}: {k} must be finite.")
   if k=="volume":
    if x<0:raise ValueError(f"Candle {i+1}: volume cannot be negative.")
   elif x<=0:raise ValueError(f"Candle {i+1}: prices must be positive.")
   r[k]=x
  if r["high"]<max(r["open"],r["close"]) or r["low"]>min(r["open"],r["close"]) or r["high"]<r["low"]:raise ValueError(f"Candle {i+1}: OHLC range is inconsistent.")
  rows.append(r)
  raw=c.get("timestamp")
  if raw in (None,""):stamp_issues.append(f"Candle {i+1} has no timestamp.")
  else:stamps.append(_timestamp(raw))
 if stamps and len(stamps)!=len(bars):stamp_issues.append("Timestamp coverage is incomplete; freshness is unknown.")
 if len(stamps)==len(bars) and stamps:
  for i in range(1,len(stamps)):
   if stamps[i]<=stamps[i-1]:raise ValueError("Candle timestamps must be unique and strictly chronological.")
 clock=now or datetime.now(timezone.utc)
 if clock.tzinfo is None or clock.utcoffset() is None:raise ValueError("Analysis clock must be timezone-aware.")
 clock=clock.astimezone(timezone.utc);last_stamp=stamps[-1] if len(stamps)==len(bars) and stamps else None
 age=(clock-last_stamp).total_seconds() if last_stamp else None;fresh="UNKNOWN";issues=list(stamp_issues)
 if last_stamp:
  if age < -60:fresh="FUTURE";issues.append("Latest candle timestamp is in the future.")
  elif age>stale_limit:fresh="STALE";issues.append("Latest candle exceeds timeframe freshness threshold.")
  else:fresh="FRESH"
 warnings=[]
 if stamps and len(stamps)==len(bars):
  for i in range(1,len(stamps)):
   if (stamps[i]-stamps[i-1]).total_seconds()>interval*4:warnings.append(f"Data gap between candles {i} and {i+1}.");break
 if not payload.get("transaction_cost_bps") and not payload.get("slippage_bps"):warnings.append("Round-trip costs are zero/unestimated.")
 closes=[r["close"] for r in rows];last=closes[-1] if closes else None
 e20,e50=_ema(closes,20),_ema(closes,50);rsi,atr,z=_rsi(closes),_atr(rows),_z(closes)
 mom=(last/closes[-21]-1)*100 if len(closes)>=21 else None
 lr=[log(closes[i]/closes[i-1]) for i in range(1,len(closes)) if closes[i]>0 and closes[i-1]>0]
 vol=stdev(lr[-20:])*100 if len(lr)>=2 else None
 atrp=(atr/last)*100 if atr is not None and last else None
 spread=((e20-e50)/last)*100 if e20 is not None and e50 is not None and last else None
 regime="UNKNOWN" if spread is None else "TRENDING_UP" if spread>=.2 else "TRENDING_DOWN" if spread<=-.2 else "RANGE_OR_TRANSITION"
 cand=[]
 if len(closes)>=MIN_HISTORY and last and e20 is not None and e50 is not None:
  if spread is not None and spread>=.25 and last>e20:cand.append(_candidate("trend_following","Trend following","LONG",.58+min(.2,spread*.15)+min(.12,max(0,mom or 0)*.025),"EMA20 above EMA50 and close above EMA20."))
  elif spread is not None and spread<=-.25 and last<e20:cand.append(_candidate("trend_following","Trend following","SHORT",.58+min(.2,abs(spread)*.15)+min(.12,max(0,-(mom or 0))*.025),"EMA20 below EMA50 and close below EMA20."))
  if mom is not None and mom>=2:cand.append(_candidate("momentum","Momentum","LONG",.55+min(.35,mom*.045),f"20-bar return {mom:.2f}%."))
  elif mom is not None and mom<=-2:cand.append(_candidate("momentum","Momentum","SHORT",.55+min(.35,abs(mom)*.045),f"20-bar return {mom:.2f}%."))
  if z is not None and z<=-2:cand.append(_candidate("mean_reversion","Mean reversion","LONG",.58+min(.3,(abs(z)-2)*.15),f"20-close z-score {z:.2f}; contrarian LONG."))
  elif z is not None and z>=2:cand.append(_candidate("mean_reversion","Mean reversion","SHORT",.58+min(.3,(abs(z)-2)*.15),f"20-close z-score {z:.2f}; contrarian SHORT."))
  prior=rows[-21:-1]
  if len(prior)==20:
   hi=max(x["high"] for x in prior);lo=min(x["low"] for x in prior)
   if rows[-1]["close"]>hi:cand.append(_candidate("breakout","Breakout","LONG",.72,"Close above preceding 20-candle high."))
   elif rows[-1]["close"]<lo:cand.append(_candidate("breakout","Breakout","SHORT",.72,"Close below preceding 20-candle low."))
 cand.sort(key=lambda c:(-c["score"],c["strategy_id"]));reasons=[]
 if len(bars)<MIN_HISTORY:reasons.append("INSUFFICIENT_HISTORY")
 if fresh=="STALE":reasons.append("STALE_DATA")
 elif fresh=="FUTURE":reasons.append("FUTURE_DATA")
 elif fresh=="UNKNOWN":reasons.append("DATA_FRESHNESS_UNKNOWN")
 if asset=="OPTIONS":reasons.append("OPTION_CONTRACT_METADATA_REQUIRED")
 if asset=="FUTURES":reasons.append("FUTURES_CONTRACT_METADATA_REQUIRED")
 if not cand:reasons.append("NO_STRATEGY_MATCH")
 if cand and cand[0]["score"]<.6:reasons.append("SIGNAL_SCORE_BELOW_THRESHOLD")
 ls=max((x["score"] for x in cand if x["side"]=="LONG"),default=0);ss=max((x["score"] for x in cand if x["side"]=="SHORT"),default=0)
 if ls>=.6 and ss>=.6 and abs(ls-ss)<=.12:reasons.append("CONFLICTING_STRATEGIES")
 costs=float(payload.get("transaction_cost_bps",0))+float(payload.get("slippage_bps",0));edge=max(abs(mom or 0)*.25,(atrp or 0)*.75)
 if cand and costs>=edge*100:reasons.append("COSTS_OVERWHELM_SIGNAL_PROXY")
 selected=cand[0] if cand and not reasons else None;action=selected["side"] if selected else "NO_TRADE";size=None
 if selected and atr is not None and atr>0 and last is not None:
  equity=float(payload["account_equity"]);riskp=float(payload["risk_percent"]);capp=float(payload["max_position_percent"])
  budget=equity*riskp/100;stop=min(atr*2,last) if action=="LONG" else atr*2;qty_risk=budget/stop;max_notional=equity*capp/100;qty_cap=max_notional/last
  qty=_floor(min(qty_risk,qty_cap));notional=qty*last;actual=qty*stop
  stop_price=last-stop if action=="LONG" else last+stop;target=last+atr*3 if action=="LONG" else last-atr*3
  size={"entry_reference_price":round(last,6),"atr14":round(atr,6),"stop_distance":round(stop,6),"stop_reference_price":round(stop_price,6),"target_reference_price":round(target,6),"risk_budget":round(budget,2),"estimated_risk":round(actual,2),"risk_percent_of_equity":round(actual/equity*100,4),"max_position_notional":round(max_notional,2),"quantity":qty,"position_notional":round(notional,2),"position_cap_applied":qty_cap<qty_risk,"assumptions":["Stop reference is 2x ATR14.","Target reference is 3x ATR14.","Quantity is capped by risk and maximum-position percentages.","Illustrative only; no order is created.","Short-side risk can exceed the stop scenario; futures contract multipliers and margin are not modeled."]}
  if qty<=0:action='NO_TRADE';selected=None;size=None;reasons.append('POSITION_SIZE_ZERO_AFTER_CAP')
 elif selected:action="NO_TRADE";selected=None;reasons.append("ATR_NOT_AVAILABLE")
 return {"status":"ANALYZED" if action!="NO_TRADE" else "NO_TRADE","symbol":symbol,"asset_class":asset,"timeframe":tf,"data_source":"SYNTHETIC_DEMO" if source=="synthetic_demo" else "USER_PROVIDED","live_data":False,"recommendation":action,"selected_strategy":selected["strategy"] if selected else None,"selected_strategy_id":selected["strategy_id"] if selected else None,"confidence_score":selected["score"] if selected else None,"confidence_semantics":"heuristic ranking score, not a calibrated probability","data_quality":{"status":fresh,"bar_count":len(bars),"last_bar_timestamp":last_stamp.isoformat() if last_stamp else None,"age_seconds":round(age,1) if age is not None else None,"freshness_threshold_seconds":stale_limit,"issues":issues,"warnings":warnings},"indicators":{"last_close":round(last,6) if last is not None else None,"ema20":round(e20,6) if e20 is not None else None,"ema50":round(e50,6) if e50 is not None else None,"rsi14":round(rsi,4) if rsi is not None else None,"atr14":round(atr,6) if atr is not None else None,"atr_percent":round(atrp,4) if atrp is not None else None,"momentum20_percent":round(mom,4) if mom is not None else None,"zscore20":round(z,4) if z is not None else None,"realized_volatility_percent_per_bar":round(vol,4) if vol is not None else None,"ema_spread_percent":round(spread,4) if spread is not None else None,"market_regime":regime},"strategy_candidates":cand,"risk_sizing":size,"no_trade_reasons":list(dict.fromkeys(reasons)),"cost_assumptions":{"transaction_cost_bps_round_trip":float(payload.get("transaction_cost_bps",0)),"slippage_bps_round_trip":float(payload.get("slippage_bps",0)),"total_round_trip_bps":round(costs,4),"signal_edge_proxy_percent":round(edge,4),"edge_proxy_is_forward_forecast":False},"disclaimer":"Screening from supplied candles only; no live data, prediction, advice or execution. Scores are heuristic, uncalibrated and not probabilities. Movement proxy is not expected return. Validate costs, liquidity, fundamentals and suitability."}
