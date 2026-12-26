import math
import pytest

from portfolio.allocation import analyze_allocations


def sample():
    return [
        {"name": "TECH ETF", "quantity": 6, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
        {"name": "Bank", "quantity": 3, "current_price": 100, "sector": "Financials", "asset_class": "Equity"},
        {"name": "Cash", "quantity": 1, "current_price": 100, "asset_class": "Cash"},
    ]


def test_allocation_weights_coverage_and_hhi():
    result = analyze_allocations(sample())
    assert result["total_market_value"] == 1000
    assert result["unique_holding_count"] == 3
    assert result["sector_classification_coverage_percent"] == 90
    assert result["asset_class_classification_coverage_percent"] == 100
    assert result["sector_allocation"][0] == {
        "label": "Technology", "market_value": 600, "weight_percent": 60.0, "position_count": 1
    }
    assert result["sector_allocation"][-1]["label"] == "Unclassified"
    assert result["sector_hhi_10000"] == 4600
    assert result["effective_sector_count"] == pytest.approx(2.1739, abs=0.0001)
    assert result["largest_holding_weight_percent"] == 60
    assert any("40%" in warning for warning in result["warnings"])
    assert any("sector" in warning.lower() for warning in result["warnings"])


def test_duplicate_holdings_are_aggregated_case_insensitively():
    result = analyze_allocations([
        {"name": "ABC", "quantity": 1, "current_price": 100, "sector": "Tech", "asset_class": "Equity"},
        {"name": "abc", "quantity": 2, "current_price": 100, "sector": "TECH", "asset_class": "equity"},
    ])
    assert result["unique_holding_count"] == 1
    assert result["positions"][0]["quantity"] == 3
    assert result["positions"][0]["market_value"] == 300
    assert result["positions"][0]["weight_percent"] == 100
    assert result["sector_allocation"][0]["market_value"] == 300


def test_duplicate_name_with_conflicting_labels_rejected():
    with pytest.raises(ValueError, match="conflicting"):
        analyze_allocations([
            {"name": "ABC", "quantity": 1, "current_price": 10, "sector": "Tech"},
            {"name": "abc", "quantity": 1, "current_price": 10, "sector": "Bank"},
        ])


@pytest.mark.parametrize("assets", [[], [None], [{"name": "", "quantity": 1, "current_price": 1}], [{}]])
def test_empty_or_malformed_inputs_rejected(assets):
    with pytest.raises(ValueError):
        analyze_allocations(assets)


@pytest.mark.parametrize("field,value", [
    ("quantity", -1), ("quantity", float("nan")), ("quantity", float("inf")),
    ("current_price", -1), ("current_price", float("nan")), ("current_price", float("inf")),
])
def test_invalid_quantity_and_price_rejected(field, value):
    asset = {"name": "A", "quantity": 1, "current_price": 1}
    asset[field] = value
    with pytest.raises(ValueError):
        analyze_allocations([asset])


def test_zero_value_portfolio_has_zero_percentages_and_warning():
    result = analyze_allocations([
        {"name": "A", "quantity": 0, "current_price": 100, "sector": "Tech", "asset_class": "Equity"}
    ])
    assert result["total_market_value"] == 0
    assert result["positions"][0]["weight_percent"] == 0
    assert result["sector_hhi_10000"] == 0
    assert result["effective_sector_count"] == 0
    assert any("zero market value" in warning.lower() for warning in result["warnings"])


@pytest.mark.parametrize("field,value", [
    ("sector", 1), ("asset_class", 1),
    ("sector", "x" * 81), ("asset_class", "x" * 81),
    ("sector", "Unclassified"), ("asset_class", "unclassified"),
])
def test_invalid_labels_rejected(field, value):
    asset = {"name": "A", "quantity": 1, "current_price": 10, field: value}
    with pytest.raises(ValueError):
        analyze_allocations([asset])


def test_allocation_grouping_is_deterministic():
    result = analyze_allocations(sample())
    assert result["sector_allocation"] == analyze_allocations(sample())["sector_allocation"]
    assert result["asset_class_allocation"] == analyze_allocations(sample())["asset_class_allocation"]

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_portfolio_analysis_api_includes_allocation_report():
    response = client.post("/api/v1/portfolio/analyze", json={"assets": sample()})
    assert response.status_code == 200
    report = response.json()["allocation"]
    assert report["sector_hhi_10000"] == 4600
    assert report["sector_classification_coverage_percent"] == 90
    assert report["asset_class_classification_coverage_percent"] == 100
    assert report["xai"]["method"]


def test_portfolio_analysis_api_rejects_conflicting_duplicate_labels():
    response = client.post("/api/v1/portfolio/analyze", json={"assets": [
        {"name": "ABC", "quantity": 1, "current_price": 10, "sector": "Technology"},
        {"name": "abc", "quantity": 1, "current_price": 10, "sector": "Bank"},
    ]})
    assert response.status_code == 422
    assert "conflicting" in response.json()["detail"]
