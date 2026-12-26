from decimal import Decimal

import pytest

from finance_engine.budget import BudgetAnalyzer


def test_budget_surplus_percentages_and_goal_gap_are_consistent():
    result = BudgetAnalyzer.analyze(
        monthly_income=50000,
        monthly_expenses={
            "housing": 16000,
            "utilities": 2000,
            "groceries": 8000,
            "transport": 3000,
            "healthcare": 1000,
            "insurance": 2000,
            "debt_payments": 5000,
            "education": 1000,
            "entertainment": 3000,
            "subscriptions": 1000,
            "other": 500,
        },
        savings_goal_monthly=10000,
    )
    assert result["status"] == "SURPLUS"
    assert result["monthly_income"] == 50000
    assert result["total_monthly_expenses"] == 42500
    assert result["monthly_surplus"] == 7500
    assert result["savings_rate_percent"] == 15
    assert result["essential_expenses_total"] == 38000
    assert result["discretionary_expenses_total"] == 4500
    assert result["debt_to_income_percent"] == 10
    assert result["savings_goal_gap"] == 2500
    assert result["xai"]["input_source"] == "user_supplied_monthly_income_and_expenses"
    assert len(result["categories"]) == 11


def test_budget_deficit_is_reported_with_negative_cashflow():
    result = BudgetAnalyzer.analyze(30000, {"housing": 20000, "debt_payments": 12000})
    assert result["status"] == "DEFICIT"
    assert result["monthly_surplus"] == -2000
    assert result["savings_rate_percent"] == pytest.approx(-6.67, abs=0.01)
    assert result["savings_goal_gap"] == 0


def test_zero_expenses_are_safe_and_unclassified_categories_rejected():
    result = BudgetAnalyzer.analyze(10000, {})
    assert result["status"] == "SURPLUS"
    assert result["total_expense_ratio_percent"] == 0
    assert result["categories"][0]["percent_of_expenses"] == 0
    with pytest.raises(ValueError, match="Unknown expense categories"):
        BudgetAnalyzer.analyze(10000, {"rent": 2000})
    with pytest.raises(ValueError, match="Unknown expense categories"):
        BudgetAnalyzer.analyze(10000, {"rent": 2000, 1: 300})


@pytest.mark.parametrize("income,expenses,goal", [
    (0, {}, 0),
    (-1, {}, 0),
    (10000, {"groceries": -1}, 0),
    (10000, {"groceries": "NaN"}, 0),
    (10000, {}, "Infinity"),
    (10000, {}, -5),
    (1_000_000_001, {}, 0),
    (10000, {"housing": 1_000_000_001}, 0),
])
def test_budget_rejects_invalid_values(income, expenses, goal):
    with pytest.raises(ValueError):
        BudgetAnalyzer.analyze(income, expenses, goal)
