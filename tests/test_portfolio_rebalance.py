import pytest
from portfolio.rebalance import plan_rebalance

def sample():
    return [{"name":"Alpha","quantity":5,"current_price":100},{"name":"Beta","quantity":5,"current_price":100}]

def test_75_25_plan_has_equal_buy_sell_notional():
    result=plan_rebalance(sample(),{"Alpha":75,"Beta":25})
    rows={r["name"]:r for r in result["positions"]}
    assert rows["Alpha"]["action"]=="BUY"
    assert rows["Alpha"]["indicative_trade_value"]==250
    assert rows["Alpha"]["indicative_trade_units"]==2.5
    assert rows["Alpha"]["weight_drift_percent"]==-25
    assert rows["Beta"]["action"]=="SELL"
    assert rows["Beta"]["indicative_trade_units"]==2.5
    assert result["buy_notional_total"]==result["sell_notional_total"]==250
    assert result["gross_trade_notional"]==500 and result["net_buy_notional"]==0

def test_balanced_targets_hold_without_trade():
    result=plan_rebalance(sample(),{"Alpha":50,"Beta":50})
    assert all(r["action"]=="HOLD" for r in result["positions"])
    assert result["gross_trade_notional"]==0
    assert result["estimated_cost_total"]==0
    assert result["estimated_net_cash_outflow"]==0


def test_optional_cost_model_estimates_costs_and_cash_needed():
    result=plan_rebalance(sample(),{"Alpha":75,"Beta":25}, {
        "commission_bps":10,"slippage_bps":25,"sell_tax_bps":50
    })
    rows={r["name"]:r for r in result["positions"]}
    assert rows["Alpha"]["estimated_commission"]==0.25
    assert rows["Alpha"]["estimated_slippage"]==0.63
    assert rows["Alpha"]["estimated_sell_tax"]==0
    assert rows["Alpha"]["estimated_total_cost"]==0.88
    assert rows["Beta"]["estimated_total_cost"]==2.13
    assert result["estimated_buy_cost_total"]==0.88
    assert result["estimated_sell_cost_total"]==2.13
    assert result["estimated_cost_total"]==3.01
    assert result["estimated_net_cash_outflow"]==3.01
    assert result["estimated_cash_required"]==3.01
    assert result["estimated_cash_released"]==0


def test_cost_assumptions_are_validated_and_default_to_zero():
    assert plan_rebalance(sample(),{"Alpha":50,"Beta":50})["cost_assumptions_bps"]=={
        "commission_bps":0.0,"slippage_bps":0.0,"sell_tax_bps":0.0
    }
    for invalid in [
        {"commission_bps":-1}, {"slippage_bps":1001}, {"sell_tax_bps":float("nan")},
        {"unknown_bps":1}, "not-an-object"
    ]:
        with pytest.raises(ValueError):
            plan_rebalance(sample(),{"Alpha":50,"Beta":50},invalid)

def test_duplicate_names_aggregate_case_insensitively():
    result=plan_rebalance([
        {"name":"Alpha","quantity":2,"current_price":100},
        {"name":"alpha","quantity":3,"current_price":100},
        {"name":"Beta","quantity":5,"current_price":100},
    ],{"ALPHA":50,"Beta":50})
    alpha=next(r for r in result["positions"] if r["name"]=="Alpha")
    assert alpha["quantity"]==5 and alpha["current_market_value"]==500

@pytest.mark.parametrize("weights",[
    {"Alpha":40,"Beta":40},{"Alpha":100,"Beta":1},{"Alpha":50},
    {"Alpha":50,"Beta":50,"Unknown":0},{"Alpha":50,"alpha":50},
])
def test_invalid_targets_rejected(weights):
    with pytest.raises(ValueError):
        plan_rebalance(sample(),weights)

@pytest.mark.parametrize("asset",[
    {"name":"Alpha","quantity":-1,"current_price":100},
    {"name":"Alpha","quantity":1,"current_price":0},
    {"name":"Alpha","quantity":float("nan"),"current_price":100},
])
def test_invalid_values_rejected(asset):
    with pytest.raises(ValueError):
        plan_rebalance([asset],{"Alpha":100})

def test_zero_value_portfolio_rejected():
    with pytest.raises(ValueError,match="greater than zero"):
        plan_rebalance([{"name":"Alpha","quantity":0,"current_price":100}],{"Alpha":100})

def test_decimal_rounding_uses_rounded_notional_for_units():
    result=plan_rebalance([
        {"name":"Alpha","quantity":1,"current_price":"10.005"},
        {"name":"Beta","quantity":1,"current_price":"10.005"},
    ],{"Alpha":60,"Beta":40})
    alpha=next(r for r in result["positions"] if r["name"]=="Alpha")
    assert alpha["indicative_trade_value"]==2.00
    assert alpha["indicative_trade_units"]==pytest.approx(0.19990005,abs=1e-8)
