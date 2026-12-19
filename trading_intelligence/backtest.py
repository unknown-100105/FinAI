"""Leakage-aware, deterministic OHLC backtests for four technical strategies.
Signals use a bar close and fill no earlier than the following bar open.
"""
from __future__ import annotations
from datetime import datetime, timezone
from math import floor, isfinite
from statistics import mean, stdev
from typing import Any, Mapping, Sequence

MIN_HISTORY = 50
STRATEGIES = {"trend_following", "momentum", "mean_reversion", "breakout"}

def _timestamp(raw: Any, index: int) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"Candle {index + 1}: timestamp is required for backtesting.")
    try:
        value = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"Candle {index + 1}: timestamp must be ISO-8601.") from None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"Candle {index + 1}: timestamp must include a timezone offset.")
    return value.astimezone(timezone.utc)

def _ema(values: Sequence[float], period: int) -> float | None:
    if len(values) < period:
        return None
    result, alpha = mean(values[:period]), 2.0 / (period + 1)
    for value in values[period:]:
        result = alpha * value + (1.0 - alpha) * result
    return result

def _atr(bars: Sequence[Mapping[str, float]], period: int = 14) -> float | None:
    if len(bars) <= period:
        return None
    tr = [max(b["high"]-b["low"], abs(b["high"]-bars[i-1]["close"]), abs(b["low"]-bars[i-1]["close"])) for i,b in enumerate(bars) if i]
    return mean(tr[-period:])

def _zscore(values: Sequence[float], period: int = 20) -> float | None:
    window = values[-period:]
    if len(window) < period:
        return None
    sd = stdev(window)
    return 0.0 if sd == 0 else (window[-1]-mean(window))/sd

def _signal(strategy: str, bars: Sequence[Mapping[str, float]], closes: Sequence[float], i: int) -> int:
    if i < MIN_HISTORY-1:
        return 0
    close = closes[i]
    if strategy == "trend_following":
        fast, slow = _ema(closes[:i+1],20), _ema(closes[:i+1],50)
        if fast is not None and slow is not None and fast>slow and close>fast: return 1
        if fast is not None and slow is not None and fast<slow and close<fast: return -1
    elif strategy == "momentum" and i>=20:
        m=(close/closes[i-20]-1)*100
        if m>=2: return 1
        if m<=-2: return -1
    elif strategy == "mean_reversion":
        z=_zscore(closes[:i+1])
        if z is not None and z<=-2: return 1
        if z is not None and z>=2: return -1
    elif strategy == "breakout":
        prior=bars[i-20:i]
        if len(prior)==20:
            if close>max(x["high"] for x in prior): return 1
            if close<min(x["low"] for x in prior): return -1
    return 0

def _exit_signal(strategy: str, side: int, bars: Sequence[Mapping[str,float]], closes: Sequence[float], i: int) -> bool:
    if i<MIN_HISTORY-1: return False
    close=closes[i]
    if strategy=="trend_following":
        ema=_ema(closes[:i+1],20)
        return ema is not None and ((side==1 and close<ema) or (side==-1 and close>ema))
    if strategy=="momentum" and i>=20:
        m=(close/closes[i-20]-1)*100
        return (side==1 and m<0) or (side==-1 and m>0)
    if strategy=="mean_reversion":
        mid=mean(closes[i-19:i+1])
        return (side==1 and close>=mid) or (side==-1 and close<=mid)
    if strategy=="breakout":
        prior=bars[i-20:i]
        if len(prior)==20:
            hi,lo=max(x["high"] for x in prior),min(x["low"] for x in prior)
            return (side==1 and close<hi) or (side==-1 and close>lo)
    return False

def _r(value: float, digits: int=6) -> float: return round(float(value),digits)

def run_backtest(payload: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValueError("Backtest payload must be a mapping.")
    raw_symbol = payload.get("symbol", "")
    raw_strategy = payload.get("strategy", "")
    raw_asset = payload.get("asset_class", "EQUITY")
    raw_timeframe = payload.get("timeframe", "1d")
    raw_source = payload.get("source", "user_provided")
    if not isinstance(raw_symbol, str):
        raise ValueError("Symbol must be text.")
    if not isinstance(raw_strategy, str):
        raise ValueError("Strategy must be text.")
    if not isinstance(raw_asset, str) or not isinstance(raw_timeframe, str) or not isinstance(raw_source, str):
        raise ValueError("Asset class, timeframe and source must be text.")
    symbol=raw_symbol.strip().upper(); strategy=raw_strategy
    asset=raw_asset.upper(); timeframe=raw_timeframe; source=raw_source
    if not symbol or len(symbol)>24: raise ValueError("Symbol must contain 1–24 characters.")
    if strategy not in STRATEGIES: raise ValueError("Unsupported strategy.")
    raw=payload.get("bars")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes, bytearray)):
        raise ValueError("Backtest bars must be a sequence of candle objects.")
    if len(raw)<MIN_HISTORY: raise ValueError(f"Backtesting requires at least {MIN_HISTORY} candles.")
    if len(raw)>2000: raise ValueError("Backtest accepts at most 2000 candles.")
    numeric_settings = {
        "initial_capital": payload.get("initial_capital", 100000),
        "risk_percent": payload.get("risk_percent", 1),
        "max_position_percent": payload.get("max_position_percent", 20),
        "transaction_cost_bps": payload.get("transaction_cost_bps", 10),
        "slippage_bps": payload.get("slippage_bps", 15),
        "max_volume_participation_percent": payload.get("max_volume_participation_percent", 10),
    }
    for name, value in numeric_settings.items():
        if isinstance(value, bool):
            raise ValueError(f"Backtest setting {name} must be numeric, not boolean.")
    try:
        capital = float(numeric_settings["initial_capital"])
        risk = float(numeric_settings["risk_percent"])
        cap = float(numeric_settings["max_position_percent"])
        fees = float(numeric_settings["transaction_cost_bps"])
        slip = float(numeric_settings["slippage_bps"])
        raw_participation = numeric_settings["max_volume_participation_percent"]
        participation=float(raw_participation)
    except (OverflowError, TypeError, ValueError):
        raise ValueError("Backtest settings must be representable finite numbers.") from None
    if not all(isfinite(x) for x in (capital,risk,cap,fees,slip,participation)): raise ValueError("Backtest settings must be finite numeric values.")
    if not 0<capital<=1e12: raise ValueError("Initial capital must be between 0 and 1e12.")
    if not 0<risk<=2: raise ValueError("Risk percent must be greater than 0 and at most 2.")
    if not 0<cap<=100: raise ValueError("Maximum position percent must be between 0 and 100.")
    if not 0<=fees<=5000 or not 0<=slip<=5000: raise ValueError("Fees and slippage must be between 0 and 5000 basis points.")
    if not 0<participation<=100: raise ValueError("Maximum volume participation must be greater than 0 and at most 100 percent.")
    bars=[]; stamps=[]
    for i,c in enumerate(raw):
        if not isinstance(c, Mapping):
            raise ValueError(f"Candle {i+1}: candle must be an object.")
        row={}
        for key in ("open","high","low","close","volume"):
            raw_value = c.get(key) if isinstance(c, Mapping) else None
            if isinstance(raw_value, bool):
                raise ValueError(f"Candle {i+1}: {key} must be numeric, not boolean.")
            try: v=float(c[key])
            except (KeyError,OverflowError,TypeError,ValueError): raise ValueError(f"Candle {i+1}: {key} must be a representable number.") from None
            if not isfinite(v): raise ValueError(f"Candle {i+1}: {key} must be finite.")
            if key=="volume":
                if v<0: raise ValueError(f"Candle {i+1}: volume cannot be negative.")
            elif v<=0: raise ValueError(f"Candle {i+1}: prices must be positive.")
            row[key]=v
        if row["high"]<max(row["open"],row["close"]) or row["low"]>min(row["open"],row["close"]) or row["high"]<row["low"]: raise ValueError(f"Candle {i+1}: OHLC range is inconsistent.")
        bars.append(row);stamps.append(_timestamp(c.get("timestamp"),i))
    if any(stamps[i]<=stamps[i-1] for i in range(1,len(stamps))): raise ValueError("Candle timestamps must be unique and strictly chronological.")
    if stamps[-1] > datetime.now(timezone.utc):
        raise ValueError("Backtest candles cannot contain future-dated timestamps.")
    closes=[b["close"] for b in bars];cash=capital;side=0;pos=None;pending=None;exit_pending=False
    trades=[];curve=[];cost_total=0.;exposure=0;fee_side=fees/20000.;slip_side=slip/20000.
    def close_position(i,raw_price,reason):
        nonlocal cash,pos,side,cost_total
        if pos is None: return
        px=raw_price*(1-slip_side if side==1 else 1+slip_side)
        gross=(px-pos["entry_price"])*pos["qty"]*side;fee=abs(px*pos["qty"])*fee_side;net=gross-fee-pos["entry_fee"]
        cash+=gross-fee;exit_slippage=abs(px-raw_price)*pos["qty"];cost_total+=fee+exit_slippage
        trades.append({"side":"LONG" if side==1 else "SHORT", "entry_timestamp":pos["entry_ts"], "exit_timestamp":stamps[i].isoformat(), "entry_price":_r(pos["entry_price"]), "exit_price":_r(px), "quantity":_r(pos["qty"]), "entry_equity":_r(pos["entry_equity"],2), "entry_notional":_r(pos["notional"],2), "position_cap_notional":_r(pos["cap_notional"],2), "risk_budget":_r(pos["risk_budget"],2), "risk_distance":_r(pos["stop_distance"]), "entry_slippage":_r(pos["entry_slippage"],2), "exit_slippage":_r(exit_slippage,2), "trade_costs":_r(pos["entry_fee"]+fee+pos["entry_slippage"]+exit_slippage,2), "gross_pnl":_r(gross,2), "entry_fee":_r(pos["entry_fee"],2), "exit_fee":_r(fee,2), "net_pnl":_r(net,2), "return_percent_on_entry_notional":_r(net/(pos["entry_price"]*pos["qty"])*100), "holding_bars":max(1,i-pos["entry_index"]+1), "entry_bar_volume":_r(pos["entry_bar_volume"],6), "entry_volume_participation_percent":_r(pos["volume_participation_percent"],4), "exit_reason":reason})
        pos=None;side=0
    for i,b in enumerate(bars):
        exposed=False
        if exit_pending and pos is not None:
            close_position(i,b["open"],"STRATEGY_EXIT");exit_pending=False
        elif pending is not None and pos is None:
            atr=pending["atr"];raw_entry=b["open"];entry=raw_entry*(1+slip_side if pending["side"]==1 else 1-slip_side)
            stop_dist=min(2*atr,entry) if pending["side"]==1 else 2*atr
            risk_budget=max(cash,0)*risk/100;cap_notional=max(cash,0)*cap/100
            volume_cap=b["volume"]*participation/100
            qty=floor(min(risk_budget/stop_dist if stop_dist>0 else 0,cap_notional/entry if entry>0 else 0,volume_cap)*1e6)/1e6
            if qty>0:
                entry_fee=qty*entry*fee_side;entry_slippage=abs(entry-raw_entry)*qty;cash-=entry_fee;cost_total+=entry_fee+entry_slippage;side=pending["side"]
                pos={"entry_price":entry,"qty":qty,"stop":entry-stop_dist if side==1 else entry+stop_dist,"target":entry+3*atr if side==1 else entry-3*atr,"entry_ts":stamps[i].isoformat(),"entry_index":i,"entry_fee":entry_fee,"entry_slippage":entry_slippage,"entry_equity":cash+entry_fee,"notional":qty*entry,"cap_notional":cap_notional,"risk_budget":risk_budget,"stop_distance":stop_dist,"entry_bar_volume":b["volume"],"volume_participation_percent":qty/b["volume"]*100 if b["volume"]>0 else 0.};exposed=True
            pending=None
        if pos is not None:
            exposed=True;stop,target=pos["stop"],pos["target"]
            if side==1:
                stop_hit,target_hit=b["low"]<=stop,b["high"]>=target
                if stop_hit: close_position(i,b["open"] if b["open"]<=stop else stop,"STOP")
                elif target_hit: close_position(i,target,"TARGET")
            else:
                stop_hit,target_hit=b["high"]>=stop,b["low"]<=target
                if stop_hit: close_position(i,b["open"] if b["open"]>=stop else stop,"STOP")
                elif target_hit: close_position(i,target,"TARGET")
        if exposed: exposure+=1
        if pos is not None:
            equity=cash+(b["close"]-pos["entry_price"])*pos["qty"]*side
            if _exit_signal(strategy,side,bars,closes,i): exit_pending=True
        else:
            equity=cash
            if i<len(bars)-1 and pending is None:
                signal=_signal(strategy,bars,closes,i);atr=_atr(bars[:i+1])
                if signal and atr and atr>0: pending={"side":signal,"atr":atr}
        curve.append({"timestamp":stamps[i].isoformat(),"equity":_r(equity,2)})
    if pos is not None:
        close_position(len(bars)-1,bars[-1]["close"],"END_OF_DATA");curve[-1]["equity"]=_r(cash,2)
    net=cash-capital
    wins=[t["net_pnl"] for t in trades if t["net_pnl"]>0]
    losses=[t["net_pnl"] for t in trades if t["net_pnl"]<0]
    gross_wins=sum(t["gross_pnl"] for t in trades if t["gross_pnl"]>0)
    gross_losses=sum(t["gross_pnl"] for t in trades if t["gross_pnl"]<0)
    peak=capital;dd=0.
    for point in curve:
        peak=max(peak,point["equity"])
        if peak>0: dd=max(dd,(peak-point["equity"])/peak*100)
    n=len(trades)
    metrics={
        "total_trades":n,"winning_trades":len(wins),"losing_trades":len(losses),
        "win_rate_percent":_r(len(wins)/n*100 if n else 0,4),"net_pnl":_r(net,2),
        "total_return_percent":_r(net/capital*100,4),"gross_profit":_r(gross_wins,2),
        "gross_loss":_r(gross_losses,2),"profit_factor":_r(gross_wins/abs(gross_losses),4) if gross_losses<0 else None,
        "expectancy_per_trade":_r(net/n,2) if n else 0.,"max_drawdown_percent":_r(dd,4),
        "total_costs":_r(cost_total,2),"exposure_percent":_r(exposure/len(bars)*100,4),
        "average_holding_bars":_r(mean(t["holding_bars"] for t in trades),2) if n else 0.,
        "buy_hold_return_percent":_r((closes[-1]/closes[0]-1)*100,4)
    }
    return {"status":"BACKTESTED","symbol":symbol,"strategy":strategy,"asset_class":asset,"timeframe":timeframe,"data_source":"SYNTHETIC_DEMO" if source=="synthetic_demo" else "USER_PROVIDED","bar_count":len(bars),"first_timestamp":stamps[0].isoformat(),"last_timestamp":stamps[-1].isoformat(),"initial_capital":_r(capital,2),"ending_equity":_r(cash,2),"metrics":metrics,"trades":trades,"equity_curve":curve,"assumptions":["Signals are calculated at candle close and filled at the next candle open; no lookahead entry.","Position size uses 2x ATR14 risk, a maximum equity-notional percentage and a maximum participation of the entry candle volume.","Target is 3x signal ATR14; stop is 2x ATR14 (long stop capped at entry). If stop and target touch in one bar, the stop is assumed first.","Strategy exits execute at the next bar open; any open position is liquidated at the final close.","Round-trip fee and slippage basis points are split evenly across entry and exit. Gap stops use the open; targets use the target price.","Fractional units to six decimals; entry participation is capped using the entry candle volume only and does not model order-book depth, intrabar volume curves, queue position, partial fills or market impact. No borrow, margin, dividends, corporate actions, funding, taxes or contract multipliers are modeled.","Profit factor uses gross trade P/L; win rate uses net P/L. Research result on supplied candles only; not a forecast or validated strategy."],"disclaimer":"Backtest results are historical calculations on supplied data, not evidence of future returns. Data quality, survivorship bias, missing corporate actions, execution assumptions and costs can materially change results. No live market data or brokerage execution is used."}
