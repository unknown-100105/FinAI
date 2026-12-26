import pytest
from fastapi.testclient import TestClient
from portfolio.stress_test import run_stress_test
from app.main import app

client=TestClient(app)
def sample():
    return [{"name":"ABC","quantity":10,"current_price":100,"sector":"Technology","asset_class":"Equity"},{"name":"Bond","quantity":5,"current_price":200,"sector":"Fixed income","asset_class":"Debt"}]

def test_additive_shocks_and_explanation():
    r=run_stress_test(sample(),"Drawdown",-10,{"technology":-20},holding_shocks={"abc":-5})
    assert r["baseline_total_value"]==2000 and r["stressed_total_value"]==1550
    assert r["net_change"]==-450 and r["net_change_percent"]==-22.5
    assert r["gross_losses"]==450 and r["gross_gains"]==0
    assert r["positions"][0]["applied_shock_percent"]==-35
    assert r["positions"][0]["gross_loss_contribution_percent"]==pytest.approx(77.7778)
    assert "not a forecast" in r["xai"]["limitations"][0].lower()

def test_combined_loss_floor():
    r=run_stress_test(sample(),"Wipeout",-80,holding_shocks={"ABC":-50})
    assert r["positions"][0]["applied_shock_percent"]==-100 and r["positions"][0]["stressed_value"]==0

def test_positive_shocks_and_offsets():
    r=run_stress_test(sample(),"Recovery",50,asset_class_shocks={"equity":25})
    assert r["stressed_total_value"]==3250 and r["gross_gains"]==1250 and r["net_change_percent"]==62.5

def test_unknown_category_or_holding_shocks_fail():
    for kwargs,match in [({"sector_shocks":{"bad":-5}},"unknown sector"),({"asset_class_shocks":{"bad":5}},"unknown asset class"),({"holding_shocks":{"xyz":5}},"unknown holding")]:
        with pytest.raises(ValueError,match=match): run_stress_test(sample(),"bad",**kwargs)

def test_duplicate_shock_keys_rejected_and_duplicate_assets_supported():
    with pytest.raises(ValueError,match="duplicate keys"): run_stress_test(sample(),"bad",sector_shocks={"Technology":-5,"technology":-4})
    r=run_stress_test([{"name":"X","quantity":1,"current_price":100},{"name":"x","quantity":2,"current_price":100}],"same",holding_shocks={"X":-10})
    assert r["baseline_total_value"]==300 and r["stressed_total_value"]==270

@pytest.mark.parametrize("shock",[float("nan"),float("inf"),-101,101])
def test_invalid_market_shock(shock):
    with pytest.raises(ValueError): run_stress_test(sample(),"bad",shock)

def test_invalid_asset_inputs_and_empty_portfolio():
    with pytest.raises(ValueError): run_stress_test([{"name":"A","quantity":-1,"current_price":2}],"bad")
    with pytest.raises(ValueError): run_stress_test([{"name":"A","quantity":1,"current_price":float("nan")}],"bad")
    with pytest.raises(ValueError): run_stress_test([],"bad")
    with pytest.raises(ValueError): run_stress_test([{"name":str(i),"quantity":1,"current_price":1} for i in range(101)],"bad")

def test_zero_value_portfolio_has_zero_percent_change():
    r=run_stress_test([{"name":"Zero","quantity":0,"current_price":10}],"zero",-100)
    assert r["baseline_total_value"]==0 and r["net_change_percent"]==0
    assert r["positions"][0]["gross_loss_contribution_percent"]==0

def test_api_returns_stress_result_and_xai():
    r=client.post("/api/v1/portfolio/stress-test",json={"scenario_name":"Drawdown","assets":sample(),"market_shock_percent":-10,"sector_shocks":{"Technology":-20},"holding_shocks":{"ABC":-5}})
    assert r.status_code==200 and r.json()["net_change"]==-450
    assert r.json()["xai"]["limitations"]

def test_api_rejects_unknown_sector_and_nonfinite_shock():
    bad=client.post("/api/v1/portfolio/stress-test",json={"scenario_name":"Drawdown","assets":sample(),"sector_shocks":{"unknown":-5}})
    nan=client.post("/api/v1/portfolio/stress-test",json={"scenario_name":"Drawdown","assets":sample(),"market_shock_percent":"NaN"})
    assert bad.status_code==422 and nan.status_code==422


def test_direct_inputs_obey_api_numeric_bounds():
    with pytest.raises(ValueError, match="at most"):
        run_stress_test([{"name":"A","quantity":1,"current_price":1_000_000_001}],"bad")
