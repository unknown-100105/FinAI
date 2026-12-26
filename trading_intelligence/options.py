"""European option strategy analytics with per-leg expiries and explicit model boundaries."""
from __future__ import annotations
from math import erf, exp, isfinite, log, pi, sqrt
from typing import Any, Mapping, Sequence

OPTIONS_STRATEGY_CATALOG = [
    {"id":"long_call","name":"Long call","status":"supported","legs":"1 long call"},
    {"id":"long_put","name":"Long put","status":"supported","legs":"1 long put"},
    {"id":"covered_call","name":"Covered call","status":"supported","legs":"long underlying + covered short call"},
    {"id":"protective_put","name":"Protective put","status":"supported","legs":"long underlying + covered long put"},
    {"id":"collar","name":"Collar","status":"supported","legs":"long underlying + covered long put + covered short call"},
    {"id":"bull_call_spread","name":"Bull call spread","status":"supported","legs":"long lower-strike call + short higher-strike call"},
    {"id":"bear_call_spread","name":"Bear call spread","status":"supported","legs":"short lower-strike call + long higher-strike call"},
    {"id":"bull_put_spread","name":"Bull put spread","status":"supported","legs":"short higher-strike put + long lower-strike put"},
    {"id":"bear_put_spread","name":"Bear put spread","status":"supported","legs":"long higher-strike put + short lower-strike put"},
    {"id":"long_straddle","name":"Long straddle","status":"supported","legs":"long call + long put at same strike"},
    {"id":"short_straddle","name":"Short straddle","status":"supported","legs":"short call + short put at same strike"},
    {"id":"long_strangle","name":"Long strangle","status":"supported","legs":"long call + long put at different strikes"},
    {"id":"short_strangle","name":"Short strangle","status":"supported","legs":"short call + short put at different strikes"},
    {"id":"iron_condor","name":"Iron condor","status":"supported","legs":"4 same-expiry options with long outer wings"},
    {"id":"call_butterfly","name":"Call butterfly","status":"supported","legs":"1 long lower call, 2 short middle calls, 1 long upper call"},
    {"id":"put_butterfly","name":"Put butterfly","status":"supported","legs":"1 long lower put, 2 short middle puts, 1 long upper put"},
    {"id":"calendar_spread","name":"Calendar spread","status":"supported_limited","legs":"Long later-expiry and short nearer-expiry option at the same strike; European mark-to-model at nearer expiry"},
    {"id":"diagonal_spread","name":"Diagonal spread","status":"supported_limited","legs":"Long later-expiry and short nearer-expiry same-type options at different strikes; European mark-to-model at nearer expiry"},
    {"id":"ratio_backspread","name":"Ratio backspread","status":"custom_legs","legs":"Generic same-expiry legs; template-specific risk review required"},
    {"id":"custom_multi_leg","name":"Custom multi-leg","status":"supported","legs":"1–8 same-expiry option/underlying legs"},
]


def _finite(value: Any, label: str) -> float:
    # bool is an int subclass in Python; accepting True/False as 1/0 can
    # silently turn malformed option inputs into plausible prices or Greeks.
    if isinstance(value, bool):
        raise ValueError(f"{label} must be numeric, not boolean.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be numeric.") from None
    if not isfinite(number):
        raise ValueError(f"{label} must be finite.")
    return number


def _cdf(value: float) -> float:
    return 0.5 * (1.0 + erf(value / sqrt(2.0)))


def _pdf(value: float) -> float:
    return exp(-0.5 * value * value) / sqrt(2.0 * pi)


def black_scholes(spot: float, strike: float, years: float, rate: float,
                  dividend: float, volatility: float, option_type: str) -> dict[str, float | None]:
    """European BSM value; vega and rho are per one percentage point.

    Validate here as well as at the API boundary: research scripts and other
    Python callers use this function directly and must not obtain plausible
    values from invalid inputs.
    """
    spot = _finite(spot, "Spot")
    strike = _finite(strike, "Strike")
    years = _finite(years, "Years to expiry")
    rate = _finite(rate, "Risk-free rate")
    dividend = _finite(dividend, "Dividend yield")
    volatility = _finite(volatility, "Volatility")
    if option_type not in {"CALL", "PUT"}:
        raise ValueError("Option type must be CALL or PUT.")
    if spot <= 0 or strike <= 0:
        raise ValueError("Spot and strike must be positive.")
    if not 0 <= years <= 10:
        raise ValueError("Years to expiry must be between 0 and 10.")
    if not -0.20 <= rate <= 0.50 or not -0.20 <= dividend <= 0.50:
        raise ValueError("Risk-free rate and dividend yield must be between -20% and 50%.")
    if not 0 < volatility <= 5:
        raise ValueError("Volatility must be greater than 0 and at most 500%.")
    if years == 0:
        intrinsic = max(spot-strike, 0.0) if option_type == "CALL" else max(strike-spot, 0.0)
        return {"price":intrinsic,"delta":None,"gamma":None,"vega_per_vol_point":None,
                "theta_per_day":None,"rho_per_rate_point":None}
    root_t=sqrt(years)
    d1=(log(spot/strike)+(rate-dividend+0.5*volatility*volatility)*years)/(volatility*root_t)
    d2=d1-volatility*root_t
    dq,dr=exp(-dividend*years),exp(-rate*years)
    density=_pdf(d1)
    if option_type=="CALL":
        price=spot*dq*_cdf(d1)-strike*dr*_cdf(d2)
        delta=dq*_cdf(d1)
        theta=(-spot*dq*density*volatility/(2*root_t)-rate*strike*dr*_cdf(d2)+dividend*spot*dq*_cdf(d1))
        rho=strike*years*dr*_cdf(d2)
    else:
        price=strike*dr*_cdf(-d2)-spot*dq*_cdf(-d1)
        delta=dq*(_cdf(d1)-1)
        theta=(-spot*dq*density*volatility/(2*root_t)+rate*strike*dr*_cdf(-d2)-dividend*spot*dq*_cdf(-d1))
        rho=-strike*years*dr*_cdf(-d2)
    gamma=dq*density/(spot*volatility*root_t)
    vega=spot*dq*density*root_t
    return {"price":max(0.0,price),"delta":delta,"gamma":gamma,
            "vega_per_vol_point":vega/100,"theta_per_day":theta/365,"rho_per_rate_point":rho/100}


def _classify(legs: Sequence[Mapping[str, Any]]) -> str:
    options=[x for x in legs if x["instrument_type"]=="OPTION"]
    underlying=[x for x in legs if x["instrument_type"]=="UNDERLYING"]
    if not underlying and len(options)==2 and options[0]["days_to_expiry"]!=options[1]["days_to_expiry"]:
        left,right=options
        if left["option_type"]==right["option_type"] and left["side"]!=right["side"]:
            long_leg=left if left["side"]=="LONG" else right
            short_leg=left if left["side"]=="SHORT" else right
            if long_leg["days_to_expiry"]>short_leg["days_to_expiry"]:
                return "calendar_spread" if long_leg["strike"]==short_leg["strike"] else "diagonal_spread"
        return "custom_multi_leg"
    if underlying:
        long_units=sum(x["quantity"]*x["multiplier"] for x in underlying if x["side"]=="LONG")
        short_units=sum(x["quantity"]*x["multiplier"] for x in underlying if x["side"]=="SHORT")
        if len(underlying)==1 and long_units>0 and short_units==0:
            calls=[x for x in options if x["option_type"]=="CALL" and x["side"]=="SHORT"]
            puts=[x for x in options if x["option_type"]=="PUT" and x["side"]=="LONG"]
            if len(options)==1 and len(calls)==1 and calls[0]["quantity"]*calls[0]["multiplier"]<=long_units:
                return "covered_call"
            if len(options)==1 and len(puts)==1 and puts[0]["quantity"]*puts[0]["multiplier"]<=long_units:
                return "protective_put"
            if len(options)==2 and len(calls)==1 and len(puts)==1:
                if calls[0]["quantity"]*calls[0]["multiplier"]<=long_units and puts[0]["quantity"]*puts[0]["multiplier"]<=long_units:
                    return "collar"
        return "custom_multi_leg"
    if len(options)==1:
        x=options[0]
        return ("long_" if x["side"]=="LONG" else "short_")+x["option_type"].lower()
    if len(options)==2:
        call=next((x for x in options if x["option_type"]=="CALL"),None)
        put=next((x for x in options if x["option_type"]=="PUT"),None)
        if call and put and call["side"]==put["side"]:
            return ("long" if call["side"]=="LONG" else "short")+("_straddle" if call["strike"]==put["strike"] else "_strangle")
        if options[0]["option_type"]==options[1]["option_type"] and options[0]["side"]!=options[1]["side"]:
            long_leg=next(x for x in options if x["side"]=="LONG")
            short_leg=next(x for x in options if x["side"]=="SHORT")
            if long_leg["option_type"]=="CALL":
                return "bull_call_spread" if long_leg["strike"]<short_leg["strike"] else "bear_call_spread"
            return "bear_put_spread" if long_leg["strike"]>short_leg["strike"] else "bull_put_spread"
    if len(options)==3 and len({x["option_type"] for x in options})==1:
        ordered=sorted(options,key=lambda x:x["strike"])
        if (ordered[0]["side"]==ordered[2]["side"]=="LONG" and ordered[1]["side"]=="SHORT"
            and abs(ordered[0]["quantity"]*ordered[0]["multiplier"]-ordered[2]["quantity"]*ordered[2]["multiplier"])<1e-9
            and abs(ordered[1]["quantity"]*ordered[1]["multiplier"]-2*ordered[0]["quantity"]*ordered[0]["multiplier"])<1e-9
            and abs((ordered[1]["strike"]-ordered[0]["strike"])-(ordered[2]["strike"]-ordered[1]["strike"]))<1e-8):
            return "call_butterfly" if ordered[0]["option_type"]=="CALL" else "put_butterfly"
    if len(options)==4:
        calls=[x for x in options if x["option_type"]=="CALL"]
        puts=[x for x in options if x["option_type"]=="PUT"]
        if len(calls)==len(puts)==2:
            sc=[x for x in calls if x["side"]=="SHORT"];lc=[x for x in calls if x["side"]=="LONG"]
            sp=[x for x in puts if x["side"]=="SHORT"];lp=[x for x in puts if x["side"]=="LONG"]
            if len(sc)==len(lc)==len(sp)==len(lp)==1:
                # A textbook iron condor has four legs in one expiry and
                # equal absolute contract units. Otherwise the payoff is a
                # ratio/unequal-expiry structure and must remain custom.
                condor_legs = [lp[0], sp[0], sc[0], lc[0]]
                units = [x["quantity"] * x["multiplier"] for x in condor_legs]
                expiries = {x["days_to_expiry"] for x in condor_legs}
                equal_units = all(abs(value - units[0]) <= 1e-9 * max(1.0, units[0]) for value in units[1:])
                ordered_wings = lp[0]["strike"] < sp[0]["strike"] < sc[0]["strike"] < lc[0]["strike"]
                if len(expiries) == 1 and equal_units and ordered_wings:
                    return "iron_condor"
    return "custom_multi_leg"


def analyze_options_strategy(payload: Mapping[str, Any]) -> dict[str, Any]:
    symbol=str(payload.get("symbol","")).strip().upper()
    if not symbol or len(symbol)>24: raise ValueError("Symbol must contain 1–24 characters.")
    spot=_finite(payload.get("spot"),"Underlying spot")
    days=_finite(payload.get("days_to_expiry"),"Days to expiry")
    rate_pct=_finite(payload.get("risk_free_rate_percent",0),"Risk-free rate")
    dividend_pct=_finite(payload.get("dividend_yield_percent",0),"Dividend yield")
    range_pct=_finite(payload.get("display_range_percent",50),"Display range")
    fee=_finite(payload.get("fee_per_unit",0),"Fee per unit")
    steps=payload.get("curve_points",61)
    if isinstance(steps,bool) or not isinstance(steps,int): raise ValueError("Curve points must be an integer.")
    if spot<=0 or days<0 or days>3650: raise ValueError("Spot must be positive and days to expiry must be between 0 and 3650.")
    if not -20<=rate_pct<=50 or not -20<=dividend_pct<=50: raise ValueError("Rates and dividend yield must be between -20% and 50%.")
    if not 10<=range_pct<=200 or not 21<=steps<=201: raise ValueError("Display range must be 10–200% and curve points 21–201.")
    if fee<0 or fee>1_000_000: raise ValueError("Fee per unit must be between 0 and 1,000,000.")
    raw_legs=payload.get("legs")
    if not isinstance(raw_legs,list) or not 1<=len(raw_legs)<=8: raise ValueError("Provide between 1 and 8 strategy legs.")
    rate,dividend=rate_pct/100,dividend_pct/100
    legs=[]
    for index,raw in enumerate(raw_legs,1):
        if not isinstance(raw,Mapping): raise ValueError(f"Leg {index} must be an object.")
        kind=str(raw.get("instrument_type","OPTION")).upper()
        side=str(raw.get("side","")).upper()
        if kind not in {"OPTION","UNDERLYING"} or side not in {"LONG","SHORT"}: raise ValueError(f"Leg {index}: unsupported instrument type or side.")
        quantity=_finite(raw.get("quantity"),f"Leg {index} quantity")
        multiplier=_finite(raw.get("multiplier",1),f"Leg {index} multiplier")
        if quantity<=0 or quantity>1_000_000 or multiplier<=0 or multiplier>1_000_000: raise ValueError(f"Leg {index}: quantity and multiplier must be positive and bounded.")
        leg={"instrument_type":kind,"side":side,"quantity":quantity,"multiplier":multiplier}
        if kind=="OPTION":
            option_type=str(raw.get("option_type","")).upper()
            strike=_finite(raw.get("strike"),f"Leg {index} strike")
            volatility=_finite(raw.get("implied_volatility_percent"),f"Leg {index} implied volatility")
            premium_raw=raw.get("market_premium")
            premium=None if premium_raw is None else _finite(premium_raw,f"Leg {index} market premium")
            if option_type not in {"CALL","PUT"} or strike<=0 or not 0<volatility<=500:
                raise ValueError(f"Leg {index}: option type, positive strike and 0–500% implied volatility are required.")
            if premium is not None and (premium<0 or premium>1e12): raise ValueError(f"Leg {index}: market premium must be between 0 and 1e12.")
            leg_days=days if raw.get("days_to_expiry") is None else _finite(raw.get("days_to_expiry"),f"Leg {index} days to expiry")
            if leg_days<0 or leg_days>3650:
                raise ValueError(f"Leg {index}: days to expiry must be between 0 and 3650.")
            leg.update({"option_type":option_type,"strike":strike,"implied_volatility_percent":volatility,
                        "market_premium":premium,"days_to_expiry":leg_days})
        elif any(raw.get(key) is not None for key in ("option_type","strike","implied_volatility_percent","market_premium","days_to_expiry")):
            raise ValueError(f"Leg {index}: underlying legs do not accept option fields.")
        legs.append(leg)

    option_expiries=sorted({float(x["days_to_expiry"]) for x in legs if x["instrument_type"]=="OPTION"})
    if len(option_expiries)>2:
        raise ValueError("At most two distinct option expiries are supported in one analysis.")
    valuation_horizon_days=min(option_expiries) if option_expiries else days
    multi_expiry=len(option_expiries)>1

    cashflow=0.0
    total_fees=0.0
    greeks={"delta":0.0,"gamma":0.0,"vega_per_vol_point":0.0,"theta_per_day":0.0,"rho_per_rate_point":0.0}
    leg_results=[]
    for index,leg in enumerate(legs,1):
        sign=1.0 if leg["side"]=="LONG" else -1.0
        units=leg["quantity"]*leg["multiplier"]
        total_fees+=units*fee
        if leg["instrument_type"]=="UNDERLYING":
            entry=spot
            model={"price":spot,"delta":1.0,"gamma":0.0,"vega_per_vol_point":0.0,"theta_per_day":0.0,"rho_per_rate_point":0.0}
            greeks["delta"]+=sign*units
        else:
            model=black_scholes(spot,leg["strike"],leg["days_to_expiry"]/365,rate,dividend,leg["implied_volatility_percent"]/100,leg["option_type"])
            entry=model["price"] if leg["market_premium"] is None else leg["market_premium"]
            for key in greeks:
                if model[key] is not None: greeks[key]+=sign*units*float(model[key])
        leg["entry_premium"]=float(entry)
        cashflow-=sign*units*float(entry)
        leg_results.append({"leg":index,"instrument_type":leg["instrument_type"],"side":leg["side"],
            "quantity":leg["quantity"],"multiplier":leg["multiplier"],"option_type":leg.get("option_type"),
            "strike":leg.get("strike"),"implied_volatility_percent":leg.get("implied_volatility_percent"),
            "days_to_expiry":leg.get("days_to_expiry"),
            "entry_premium":round(float(entry),8),"theoretical_value":round(float(model["price"]),8),
            "model_minus_entry":round(float(model["price"])-float(entry),8),
            "greeks_per_leg":{key:None if model[key] is None else round(float(model[key])*sign*units,8) for key in greeks}})
    greeks_undefined=any(x["instrument_type"]=="OPTION" and x["days_to_expiry"]==0 for x in legs)
    greeks_output={key:None for key in greeks} if greeks_undefined else {key:round(value,8) for key,value in greeks.items()}
    greek_note=("At least one option leg is already at expiry, so aggregate Greeks are withheld."
                if greeks_undefined else
                "Signed aggregate Greeks use each leg's own expiry and include quantity and multiplier; vega/rho are per percentage point.")
    total_fee=total_fees
    def horizon_pnl(terminal:float)->float:
        result=-total_fee
        for leg in legs:
            sign=1.0 if leg["side"]=="LONG" else -1.0
            units=leg["quantity"]*leg["multiplier"]
            if leg["instrument_type"]=="UNDERLYING":
                scenario_value=terminal
            else:
                remaining_days=max(0.0,leg["days_to_expiry"]-valuation_horizon_days)
                if remaining_days==0:
                    scenario_value=(max(terminal-leg["strike"],0) if leg["option_type"]=="CALL"
                                    else max(leg["strike"]-terminal,0))
                else:
                    scenario_value=float(black_scholes(max(terminal,1e-12),leg["strike"],remaining_days/365,
                        rate,dividend,leg["implied_volatility_percent"]/100,leg["option_type"])["price"])
            result+=sign*units*(scenario_value-leg["entry_premium"])
        return result
    low=max(0.0,spot*(1-range_pct/100))
    high=spot*(1+range_pct/100)
    curve=[]
    for i in range(steps):
        terminal=low+(high-low)*i/(steps-1)
        curve.append({"terminal_spot":round(terminal,8),"profit_loss":round(horizon_pnl(terminal),8)})
    breakevens=[]
    for left,right in zip(curve,curve[1:]):
        x1,y1=left["terminal_spot"],left["profit_loss"]
        x2,y2=right["terminal_spot"],right["profit_loss"]
        if y1==0: breakevens.append(x1)
        elif y1*y2<0: breakevens.append(x1+(0-y1)*(x2-x1)/(y2-y1))
    if curve[-1]["profit_loss"]==0: breakevens.append(curve[-1]["terminal_spot"])
    breakevens=sorted({round(x,6) for x in breakevens})
    values=[x["profit_loss"] for x in curve]
    best,worst=max(values),min(values)
    signed_initial_cashflow=cashflow
    return {
        "status":"ANALYZED","symbol":symbol,"strategy_classification":_classify(legs),
        "expiry_days":days,"valuation_horizon_days":valuation_horizon_days,
        "payoff_curve_kind":"AT_NEAREST_EXPIRY" if multi_expiry else "AT_EXPIRY",
        "payoff_curve_note":("P/L is marked at the nearest option expiry. Later-expiry European legs are repriced with remaining time using their individual, unchanged user-supplied IV."
                             if multi_expiry else "P/L is intrinsic expiry value less entry premium and configured fees."),
        "underlying_spot":spot,"pricing_model":"BLACK_SCHOLES_MERTON_EUROPEAN",
        "theoretical_value_source":"Model value; supplied market premium is used for entry cashflow only.",
        "net_initial_cashflow":round(signed_initial_cashflow-total_fee,8),
        "net_debit":round(max(0,-signed_initial_cashflow),8),"net_credit":round(max(0,signed_initial_cashflow),8),
        "estimated_fees":round(total_fee,8),"aggregate_greeks":greeks_output,"greeks_note":greek_note,
        "legs":leg_results,"breakeven_estimates":breakevens,
        "display_range":{"low":round(low,8),"high":round(high,8),"points":steps},
        "expiry_payoff_curve":curve,
        "display_range_summary":{"best_profit_in_display_range":round(best,8),"worst_loss_in_display_range":round(worst,8),
            "best_terminal_spot_in_display_range":curve[values.index(best)]["terminal_spot"],
            "worst_terminal_spot_in_display_range":curve[values.index(worst)]["terminal_spot"],
            "warning":"Extrema apply only inside the displayed spot range; they are not global maximum profit/loss or margin requirements."},
        "assumptions":[
            "European Black-Scholes-Merton pricing with continuous dividend yield; American early exercise is not modeled.",
            "Each option leg uses its own days_to_expiry; omitted leg values inherit the shared expiry input.",
            "Single-expiry payoff uses intrinsic value at expiry. Multi-expiry payoff is marked at the nearest expiry; later legs are repriced with remaining time and unchanged per-leg user IV.",
            "The multi-expiry scenario is a one-horizon mark-to-model sensitivity, not a path simulation; volatility surface evolution, skew, jumps and interim hedging are not modeled.",
            "Supplied market premiums, when present, determine entry cashflow; otherwise theoretical prices are used.",
            "Greeks are theoretical local sensitivities at the initial spot, not forecasts or broker risk values.",
            "Contract multiplier is user-supplied; exchange lot size, margin, exercise, assignment, taxes and settlement are not verified."
        ],
        "live_quotes":False,"broker_execution":False,
        "disclaimer":"Educational scenario analysis only. Verify contract specifications, exercise style, lot size, expiry, margin, liquidity, fees, taxes and settlement with the relevant exchange/broker before any real decision."
    }
