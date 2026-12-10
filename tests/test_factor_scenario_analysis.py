import pytest
from trading_intelligence.scenario_analysis import run_factor_scenarios

def test_factor_scenarios_attribute_signed_hedges():
    result = run_factor_scenarios([{"symbol":"LONG","market_value":10000,"factor_betas":{"equity":1}}, {"symbol":"HEDGE","market_value":-4000,"factor_betas":{"equity":0.5}}], [{"name":"selloff","shocks":{"EQUITY":-0.1}}])
    scenario = result["scenarios"][0]
    assert scenario["estimated_pnl"] == -800
    assert [x["estimated_pnl"] for x in scenario["position_contributions"]] == [-1000, 200]
    assert result["status"] == "SCENARIO_RESEARCH_ONLY"

@pytest.mark.parametrize("bad", [True, float("nan"), float("inf"), "bad"])
def test_rejects_invalid_shocks(bad):
    with pytest.raises(ValueError): run_factor_scenarios([{"symbol":"A","market_value":100,"factor_betas":{"equity":1}}], [{"name":"bad","shocks":{"equity":bad}}])

def test_rejects_unknown_and_out_of_range_shocks():
    pos = [{"symbol":"A","market_value":100,"factor_betas":{"equity":1}}]
    with pytest.raises(ValueError, match="unknown scenario factor"): run_factor_scenarios(pos, [{"name":"unknown","shocks":{"rates":0.1}}])
    with pytest.raises(ValueError, match="between -1 and"): run_factor_scenarios(pos, [{"name":"large","shocks":{"equity":1.1}}])

def test_rejects_duplicate_symbols_after_normalization():
    pos = [{"symbol":"abc","market_value":1,"factor_betas":{"equity":1}}, {"symbol":"ABC","market_value":1,"factor_betas":{"equity":1}}]
    with pytest.raises(ValueError, match="unique"): run_factor_scenarios(pos, [{"name":"x","shocks":{"equity":0.1}}])