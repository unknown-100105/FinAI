from math import isclose, exp
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.trading_intelligence_api import router
from trading_intelligence.options import OPTIONS_STRATEGY_CATALOG, analyze_options_strategy, black_scholes
from trading_intelligence.catalog import build_catalog

isolated_app=FastAPI()
isolated_app.include_router(router)
client=TestClient(isolated_app)

def base(**changes):
    payload={"symbol":"NIFTY","spot":100,"days_to_expiry":365,"risk_free_rate_percent":5,
        "dividend_yield_percent":0,"display_range_percent":100,"curve_points":101,"fee_per_unit":0,
        "legs":[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
            "option_type":"CALL","strike":100,"implied_volatility_percent":20}]}
    payload.update(changes)
    return payload

def test_black_scholes_reference_values_and_put_call_parity():
    call=black_scholes(100,100,1,.05,0,.2,"CALL")
    put=black_scholes(100,100,1,.05,0,.2,"PUT")
    assert isclose(call["price"],10.45058357,rel_tol=1e-7)
    assert isclose(put["price"],5.57352602,rel_tol=1e-7)
    assert isclose(call["price"]-put["price"],100-100*exp(-.05),rel_tol=1e-7)


@pytest.mark.parametrize("args", [
    (0, 100, 1, .05, 0, .2, "CALL"),
    (100, 0, 1, .05, 0, .2, "CALL"),
    (100, 100, -1, .05, 0, .2, "CALL"),
    (100, 100, 1, .05, 0, 0, "CALL"),
    (100, 100, 1, .05, 0, float("nan"), "CALL"),
    (100, 100, 1, .05, 0, .2, "BINARY"),
])
def test_black_scholes_rejects_invalid_direct_inputs(args):
    with pytest.raises(ValueError):
        black_scholes(*args)


def test_black_scholes_expiry_intrinsic_rejects_unknown_option_type():
    with pytest.raises(ValueError, match="CALL or PUT"):
        black_scholes(100, 100, 0, .05, 0, .2, "OTHER")

def test_long_call_greeks_and_breakeven():
    result=analyze_options_strategy(base())
    assert result["strategy_classification"]=="long_call"
    assert result["aggregate_greeks"]["delta"]>0
    assert result["aggregate_greeks"]["vega_per_vol_point"]>0
    assert result["aggregate_greeks"]["theta_per_day"]<0
    assert len(result["expiry_payoff_curve"])==101
    assert result["breakeven_estimates"]==pytest.approx([110.450584],abs=.02)

def test_long_put_has_negative_delta_and_positive_gamma():
    result=analyze_options_strategy(base(legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
        "option_type":"PUT","strike":100,"implied_volatility_percent":20}]))
    assert result["strategy_classification"]=="long_put"
    assert result["aggregate_greeks"]["delta"]<0
    assert result["aggregate_greeks"]["gamma"]>0

def test_bull_call_spread_and_display_range_payoff():
    result=analyze_options_strategy(base(legs=[
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL","strike":95,"implied_volatility_percent":20},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"CALL","strike":105,"implied_volatility_percent":20}]))
    assert result["strategy_classification"]=="bull_call_spread"
    assert len(result["breakeven_estimates"])==1
    assert result["display_range_summary"]["best_profit_in_display_range"]>0
    assert result["display_range_summary"]["worst_loss_in_display_range"]<0
    assert "not global" in result["display_range_summary"]["warning"]

def test_long_straddle_detected():
    legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":kind,"strike":100,"implied_volatility_percent":20} for kind in ("CALL","PUT")]
    result=analyze_options_strategy(base(legs=legs))
    assert result["strategy_classification"]=="long_straddle"
    assert result["aggregate_greeks"]["gamma"]>0

def test_iron_condor_detected():
    legs=[
      {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"PUT","strike":80,"implied_volatility_percent":20},
      {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"PUT","strike":90,"implied_volatility_percent":20},
      {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"CALL","strike":110,"implied_volatility_percent":20},
      {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL","strike":120,"implied_volatility_percent":20}]
    assert analyze_options_strategy(base(legs=legs))["strategy_classification"]=="iron_condor"

def test_covered_call_and_underlying_delta_are_included():
    legs=[
      {"instrument_type":"UNDERLYING","side":"LONG","quantity":50,"multiplier":1},
      {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":50,"option_type":"CALL","strike":110,"implied_volatility_percent":20}]
    result=analyze_options_strategy(base(legs=legs))
    assert result["strategy_classification"]=="covered_call"
    assert 0<result["aggregate_greeks"]["delta"]<50

def test_uncovered_short_call_is_not_mislabelled_covered():
    legs=[
      {"instrument_type":"UNDERLYING","side":"LONG","quantity":10,"multiplier":1},
      {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":50,"option_type":"CALL","strike":110,"implied_volatility_percent":20}]
    assert analyze_options_strategy(base(legs=legs))["strategy_classification"]=="custom_multi_leg"

def test_expiry_uses_intrinsic_and_greeks_are_undefined():
    result=analyze_options_strategy(base(days_to_expiry=0,legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
        "option_type":"CALL","strike":90,"implied_volatility_percent":20}]))
    assert result["legs"][0]["theoretical_value"]==10
    assert result["aggregate_greeks"]["delta"] is None
    assert result["expiry_payoff_curve"][50]["profit_loss"]==0

def test_market_premium_controls_entry_cashflow_only():
    result=analyze_options_strategy(base(legs=[{"instrument_type":"OPTION","side":"LONG","quantity":2,"multiplier":25,
        "option_type":"CALL","strike":100,"implied_volatility_percent":20,"market_premium":12}]))
    assert result["legs"][0]["entry_premium"]==12
    assert result["legs"][0]["theoretical_value"]==pytest.approx(10.45058357)
    assert result["net_debit"]==600

def test_calendar_spread_reprices_later_leg_at_nearest_expiry():
    short_entry=black_scholes(100,100,30/365,.05,0,.20,"CALL")["price"]
    long_entry=black_scholes(100,100,60/365,.05,0,.22,"CALL")["price"]
    long_remaining=black_scholes(100,100,30/365,.05,0,.22,"CALL")["price"]
    legs=[
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"CALL",
         "strike":100,"implied_volatility_percent":20,"days_to_expiry":30},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL",
         "strike":100,"implied_volatility_percent":22,"days_to_expiry":60},
    ]
    result=analyze_options_strategy(base(legs=legs))
    assert result["strategy_classification"]=="calendar_spread"
    assert result["payoff_curve_kind"]=="AT_NEAREST_EXPIRY"
    assert result["valuation_horizon_days"]==30
    assert result["legs"][1]["days_to_expiry"]==60
    assert result["expiry_payoff_curve"][50]["terminal_spot"]==100
    assert result["expiry_payoff_curve"][50]["profit_loss"]==pytest.approx(
        short_entry-long_entry+long_remaining,abs=1e-6
    )
    assert "remaining time" in result["payoff_curve_note"]


def test_diagonal_spread_requires_later_long_leg_and_different_strike():
    legs=[
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"CALL",
         "strike":100,"implied_volatility_percent":20,"days_to_expiry":20},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL",
         "strike":105,"implied_volatility_percent":24,"days_to_expiry":50},
    ]
    result=analyze_options_strategy(base(legs=legs))
    assert result["strategy_classification"]=="diagonal_spread"
    assert result["payoff_curve_kind"]=="AT_NEAREST_EXPIRY"
    assert result["valuation_horizon_days"]==20


def test_single_expiry_legacy_payload_keeps_intrinsic_payoff():
    result=analyze_options_strategy(base())
    assert result["payoff_curve_kind"]=="AT_EXPIRY"
    assert result["valuation_horizon_days"]==365
    assert result["expiry_payoff_curve"][50]["terminal_spot"]==100
    assert result["expiry_payoff_curve"][50]["profit_loss"]==pytest.approx(-10.45058357,abs=1e-6)


def test_more_than_two_distinct_option_expiries_are_rejected():
    legs=[
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL","strike":90,"implied_volatility_percent":20,"days_to_expiry":10},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"CALL","strike":100,"implied_volatility_percent":20,"days_to_expiry":20},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"CALL","strike":110,"implied_volatility_percent":20,"days_to_expiry":30},
    ]
    with pytest.raises(ValueError,match="At most two distinct option expiries"):
        analyze_options_strategy(base(legs=legs))

def test_api_analysis_and_catalog():
    response=client.post("/api/v1/trading-intelligence/options/analyze",json=base())
    assert response.status_code==200,response.text
    assert response.json()["live_quotes"] is False
    assert response.json()["pricing_model"]=="BLACK_SCHOLES_MERTON_EUROPEAN"
    catalog=client.get("/api/v1/trading-intelligence/options/strategies")
    assert catalog.status_code==200
    assert {x["id"]:x for x in catalog.json()["strategies"]}["long_straddle"]["status"]=="supported"
    assert {x["id"]:x for x in catalog.json()["strategies"]}["calendar_spread"]["status"]=="supported_limited"

@pytest.mark.parametrize("change",[
    {"spot":0},{"days_to_expiry":-1},{"risk_free_rate_percent":60},{"display_range_percent":5},{"curve_points":5},
    {"legs":[]},{"legs":[{"instrument_type":"OPTION","side":"LONG","quantity":1,"option_type":"CALL","strike":100,"implied_volatility_percent":0}]}
])
def test_invalid_inputs_are_rejected(change):
    response=client.post("/api/v1/trading-intelligence/options/analyze",json=base(**change))
    assert response.status_code==422

def test_api_accepts_per_leg_expiry_and_returns_nearest_horizon():
    payload=base(legs=[
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,"option_type":"PUT",
         "strike":100,"implied_volatility_percent":20,"days_to_expiry":15},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,"option_type":"PUT",
         "strike":100,"implied_volatility_percent":22,"days_to_expiry":45},
    ])
    response=client.post("/api/v1/trading-intelligence/options/analyze",json=payload)
    assert response.status_code==200,response.text
    assert response.json()["strategy_classification"]=="calendar_spread"
    assert response.json()["valuation_horizon_days"]==15


@pytest.mark.parametrize("expiry",[-1,3651])
def test_api_rejects_out_of_range_per_leg_expiry(expiry):
    payload=base(legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
        "option_type":"CALL","strike":100,"implied_volatility_percent":20,"days_to_expiry":expiry}])
    assert client.post("/api/v1/trading-intelligence/options/analyze",json=payload).status_code==422


def test_unknown_fields_are_rejected():
    payload=base();payload["unexpected"]=True
    assert client.post("/api/v1/trading-intelligence/options/analyze",json=payload).status_code==422


def test_long_call_payoff_is_monotone_over_terminal_spot_grid():
    result=analyze_options_strategy(base())
    pnl=[point["profit_loss"] for point in result["expiry_payoff_curve"]]
    assert all(right>=left for left,right in zip(pnl,pnl[1:]))


def test_long_put_payoff_is_nonincreasing_over_terminal_spot_grid():
    payload=base(legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
        "option_type":"PUT","strike":100,"implied_volatility_percent":20}])
    result=analyze_options_strategy(payload)
    pnl=[point["profit_loss"] for point in result["expiry_payoff_curve"]]
    assert all(right<=left for left,right in zip(pnl,pnl[1:]))


def test_contract_multiplier_scales_payoff_and_greeks_linearly():
    one=analyze_options_strategy(base())
    two=analyze_options_strategy(base(legs=[{"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":2,
        "option_type":"CALL","strike":100,"implied_volatility_percent":20}]))
    assert two["aggregate_greeks"]["delta"]==pytest.approx(2*one["aggregate_greeks"]["delta"])
    assert two["aggregate_greeks"]["gamma"]==pytest.approx(2*one["aggregate_greeks"]["gamma"])
    assert two["expiry_payoff_curve"][80]["profit_loss"]==pytest.approx(2*one["expiry_payoff_curve"][80]["profit_loss"])


def test_fees_reduce_long_option_payoff_by_quantity_times_multiplier():
    free=analyze_options_strategy(base())
    charged=analyze_options_strategy(base(fee_per_unit=2))
    assert charged["estimated_fees"]==2
    assert charged["expiry_payoff_curve"][80]["profit_loss"]==pytest.approx(
        free["expiry_payoff_curve"][80]["profit_loss"]-2
    )


def test_unbounded_short_call_is_explicitly_not_given_global_loss_claim():
    payload=base(legs=[{"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,
        "option_type":"CALL","strike":100,"implied_volatility_percent":20}])
    result=analyze_options_strategy(payload)
    assert result["strategy_classification"]=="short_call"
    warning=result["display_range_summary"]["warning"].lower()
    assert "not global" in warning
    assert "margin requirements" in warning



def test_named_options_strategies_are_discoverable_with_explicit_boundaries():
    catalog = build_catalog()
    strategies = {item["id"]: item for item in catalog["strategies"]}
    expected = {
        "covered_call", "protective_put", "collar", "straddle_strangle",
        "vertical_spread", "iron_condor", "butterfly",
    }
    assert expected <= strategies.keys()
    for strategy_id in expected:
        strategy = strategies[strategy_id]
        assert strategy["status"] == "implemented_limited"
        assert strategy["prerequisites"]
        assert strategy["risk_disclosure"]
    assert "margin" in " ".join(strategies["iron_condor"]["prerequisites"]).lower()
    assert "assignment" in strategies["covered_call"]["risk_disclosure"].lower()


@pytest.mark.parametrize("index", range(6))
def test_black_scholes_rejects_boolean_numeric_arguments(index):
    args = [100, 100, 1, .05, 0, .2, "CALL"]
    args[index] = True
    with pytest.raises(ValueError, match="not boolean"):
        black_scholes(*args)


@pytest.mark.parametrize("change", [
    {"spot": True},
    {"days_to_expiry": True},
    {"risk_free_rate_percent": True},
    {"dividend_yield_percent": True},
    {"display_range_percent": True},
    {"fee_per_unit": True},
    {"legs": [{"instrument_type": "OPTION", "side": "LONG", "quantity": True,
               "multiplier": 1, "option_type": "CALL", "strike": 100,
               "implied_volatility_percent": 20}]},
])
def test_options_strategy_rejects_boolean_numeric_inputs(change):
    with pytest.raises(ValueError, match="not boolean"):
        analyze_options_strategy(base(**change))


@pytest.mark.parametrize("change", [
    {"quantity": 2},
    {"multiplier": 2},
])
def test_unequal_contract_units_are_not_misclassified_as_iron_condor(change):
    legs = [
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
         "option_type":"PUT","strike":80,"implied_volatility_percent":20},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,
         "option_type":"PUT","strike":90,"implied_volatility_percent":20},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,
         "option_type":"CALL","strike":110,"implied_volatility_percent":20},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
         "option_type":"CALL","strike":120,"implied_volatility_percent":20},
    ]
    legs[2].update(change)
    assert analyze_options_strategy(base(legs=legs))["strategy_classification"] == "custom_multi_leg"


def test_mixed_expiry_four_leg_condor_shape_is_not_misclassified():
    legs = [
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
         "option_type":"PUT","strike":80,"implied_volatility_percent":20,"days_to_expiry":30},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,
         "option_type":"PUT","strike":90,"implied_volatility_percent":20,"days_to_expiry":30},
        {"instrument_type":"OPTION","side":"SHORT","quantity":1,"multiplier":1,
         "option_type":"CALL","strike":110,"implied_volatility_percent":20,"days_to_expiry":45},
        {"instrument_type":"OPTION","side":"LONG","quantity":1,"multiplier":1,
         "option_type":"CALL","strike":120,"implied_volatility_percent":20,"days_to_expiry":45},
    ]
    assert analyze_options_strategy(base(legs=legs))["strategy_classification"] == "custom_multi_leg"
