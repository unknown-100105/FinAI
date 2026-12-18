import pytest
from fastapi.testclient import TestClient

from app.main import app
from portfolio.workspace_analytics import summarize_manual_holdings

client = TestClient(app)


def test_summary_reports_market_value_and_only_known_cost_basis():
    result = summarize_manual_holdings([
        {"name": "AAA", "quantity": 10, "current_price": 12, "cost_basis": 100, "asset_class": "EQUITY", "sector": "Tech"},
        {"name": "BBB", "quantity": 2, "current_price": 20, "cost_basis": None, "asset_class": "ETF", "sector": None},
    ])
    assert result["market_value"] == 160
    assert result["known_cost_basis"] == 100
    assert result["unrealized_pnl_on_known_cost_basis"] == 20
    assert result["cost_basis_known_count"] == 1
    assert result["cost_basis_missing_count"] == 1
    assert result["cost_basis_coverage_percent"] == 50
    assert result["asset_class_allocation"][0]["label"] == "EQUITY"
    assert result["sector_allocation"][-1]["label"] == "Unclassified"
    assert result["valuation_source"] == "USER_SUPPLIED"
    assert result["live_prices"] is False


def test_summary_empty_portfolio_has_no_fake_zero_return():
    result = summarize_manual_holdings([])
    assert result["status"] == "EMPTY"
    assert result["market_value"] == 0
    assert result["cost_basis_coverage_percent"] is None
    assert result["unrealized_pnl_on_known_cost_basis"] is None


def test_summary_rejects_boolean_and_non_finite_valuation_inputs():
    with pytest.raises(ValueError, match="quantity and price"):
        summarize_manual_holdings([{"quantity": True, "current_price": 10, "cost_basis": 10}])
    with pytest.raises(ValueError, match="cost basis must be numeric"):
        summarize_manual_holdings([{"quantity": 1, "current_price": 10, "cost_basis": True}])
    with pytest.raises(ValueError, match="not finite"):
        summarize_manual_holdings([{"quantity": 1e308, "current_price": 1e308, "cost_basis": None}])


def test_summary_api_reads_saved_holdings_and_marks_manual_source(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PORTFOLIO_DB", str(tmp_path / "portfolio.sqlite3"))
    created = client.post("/api/v1/portfolio/workspace/holdings", json={
        "name": "NIFTY ETF", "quantity": 4, "current_price": 250,
        "cost_basis": 900, "asset_class": "ETF", "sector": "Index",
    })
    assert created.status_code == 200, created.text
    response = client.get("/api/v1/portfolio/workspace/summary")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["market_value"] == 1000
    assert body["unrealized_pnl_on_known_cost_basis"] == 100
    assert body["asset_class_allocation"] == [
        {"label": "ETF", "market_value": 1000, "allocation_percent": 100}
    ]
    assert body["broker_reconciled"] is False


def test_summary_rejects_finite_rows_whose_aggregate_market_value_overflows():
    # Each row is finite; the aggregate is not. Never serialize Infinity/NaN
    # into an otherwise apparently valid portfolio summary.
    with pytest.raises(ValueError, match="Portfolio market value exceeds"):
        summarize_manual_holdings([
            {"quantity": 1e308, "current_price": 1, "cost_basis": None},
            {"quantity": 1e308, "current_price": 1, "cost_basis": None},
        ])

 
def test_summary_reports_label_concentration_without_claiming_correlation_risk():
    result = summarize_manual_holdings([
        {"quantity": 8, "current_price": 100, "cost_basis": 700, "asset_class": "EQUITY", "sector": "Tech"},
        {"quantity": 2, "current_price": 100, "cost_basis": 180, "asset_class": "ETF", "sector": "Finance"},
    ])
    c = result["concentration"]["asset_class"]
    assert c["group_count"] == 2
    assert c["largest_group"] == "EQUITY"
    assert c["largest_allocation_percent"] == 80
    assert c["herfindahl_index"] == 0.68
    assert c["effective_group_count"] == pytest.approx(1 / 0.68, rel=1e-4)
    assert "Not correlation-adjusted risk" in result["concentration"]["interpretation"]


def test_empty_summary_has_null_concentration_not_fake_diversification():
    c = summarize_manual_holdings([])["concentration"]["asset_class"]
    assert c["group_count"] == 0
    assert c["herfindahl_index"] is None
    assert c["effective_group_count"] is None


def test_zero_market_value_does_not_claim_a_largest_or_diversified_group():
    result = summarize_manual_holdings([
        {"quantity": 3, "current_price": 0, "cost_basis": 10, "asset_class": "EQUITY", "sector": "Tech"},
        {"quantity": 2, "current_price": 0, "cost_basis": 5, "asset_class": "ETF", "sector": "Finance"},
    ])
    concentration = result["concentration"]["asset_class"]
    assert concentration["group_count"] == 2
    assert concentration["largest_group"] is None
    assert concentration["largest_allocation_percent"] is None
    assert concentration["herfindahl_index"] is None
    assert concentration["effective_group_count"] is None
