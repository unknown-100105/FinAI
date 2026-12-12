"""Deterministic monthly cash-flow and budget analysis for FinAI.

This module uses only user-supplied amounts. Thresholds are optional heuristics,
not financial advice or a universal budgeting rule.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_AMOUNT = Decimal("1000000000.00")
CATEGORY_ORDER = (
    "housing", "utilities", "groceries", "transport", "healthcare",
    "insurance", "debt_payments", "education", "entertainment",
    "subscriptions", "other",
)
CATEGORY_LABELS = {
    "housing": "Housing",
    "utilities": "Utilities",
    "groceries": "Groceries",
    "transport": "Transport",
    "healthcare": "Healthcare",
    "insurance": "Insurance",
    "debt_payments": "Debt payments",
    "education": "Education",
    "entertainment": "Entertainment",
    "subscriptions": "Subscriptions",
    "other": "Other",
}
ESSENTIAL_CATEGORIES = frozenset({
    "housing", "utilities", "groceries", "transport", "healthcare",
    "insurance", "debt_payments", "education",
})


def _decimal(value: Any, label: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{label} must be a valid number.") from None
    if not amount.is_finite():
        raise ValueError(f"{label} must be finite.")
    if amount < ZERO:
        raise ValueError(f"{label} cannot be negative.")
    if amount > MAX_AMOUNT:
        raise ValueError(f"{label} must not exceed 1,000,000,000.")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _money(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _percent(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


class BudgetAnalyzer:
    """Analyze a single month of income and expenses without storing data."""

    @staticmethod
    def analyze(
        monthly_income: Any,
        monthly_expenses: Mapping[str, Any],
        savings_goal_monthly: Any = ZERO,
    ) -> dict[str, Any]:
        income = _decimal(monthly_income, "Monthly income")
        if income <= ZERO:
            raise ValueError("Monthly income must be greater than zero.")

        if not isinstance(monthly_expenses, Mapping):
            raise ValueError("Monthly expenses must be a category mapping.")
        unknown = sorted(str(key) for key in monthly_expenses if key not in CATEGORY_ORDER)
        if unknown:
            raise ValueError("Unknown expense categories: " + ", ".join(unknown))

        expenses = {
            key: _decimal(monthly_expenses.get(key, ZERO), f"{CATEGORY_LABELS[key]} expense")
            for key in CATEGORY_ORDER
        }
        goal = _decimal(savings_goal_monthly, "Monthly savings goal")
        total = sum(expenses.values(), ZERO)
        surplus = income - total
        expense_ratio = total / income * Decimal("100")
        savings_rate = surplus / income * Decimal("100")
        essential_total = sum(
            (expenses[key] for key in CATEGORY_ORDER if key in ESSENTIAL_CATEGORIES), ZERO
        )
        discretionary_total = total - essential_total
        debt = expenses["debt_payments"]
        goal_gap = max(goal - surplus, ZERO) if goal > ZERO else ZERO

        category_breakdown = []
        for key in CATEGORY_ORDER:
            amount = expenses[key]
            category_breakdown.append({
                "key": key,
                "label": CATEGORY_LABELS[key],
                "expense": _money(amount),
                "percent_of_income": _percent(amount / income * Decimal("100")),
                "percent_of_expenses": _percent(amount / total * Decimal("100")) if total else 0.0,
                "classification": "essential" if key in ESSENTIAL_CATEGORIES else "discretionary",
            })

        recommendations: list[str] = []
        if surplus < ZERO:
            recommendations.append(
                "Expenses exceed monthly income. Review recurring commitments and discretionary categories before taking on new obligations."
            )
        elif surplus == ZERO:
            recommendations.append(
                "Income and expenses are equal for this month; there is no cash-flow buffer in the entered figures."
            )
        else:
            recommendations.append(
                "A positive monthly surplus is shown. Consider assigning it to goals, reserves or debt priorities based on your circumstances."
            )

        housing_ratio = expenses["housing"] / income * Decimal("100")
        debt_ratio = debt / income * Decimal("100")
        discretionary_ratio = discretionary_total / income * Decimal("100")
        if housing_ratio > Decimal("30"):
            recommendations.append(
                "Housing is above the 30% budgeting heuristic. This is a rule of thumb, not a universal affordability test."
            )
        if debt_ratio > Decimal("35"):
            recommendations.append(
                "Debt payments are above the 35% debt-to-income heuristic used in some budgeting discussions; lender definitions and personal circumstances differ."
            )
        if surplus >= ZERO and savings_rate < Decimal("20"):
            recommendations.append(
                "The entered surplus is below 20% of income. A 20% savings benchmark is a general guideline and may not suit every situation."
            )
        if goal > ZERO:
            if surplus >= goal:
                recommendations.append("Your entered monthly surplus meets the savings goal you supplied.")
            else:
                recommendations.append(
                    f"The entered surplus is short of your monthly savings goal by {_money(goal_gap):.2f}."
                )
        if discretionary_ratio > Decimal("25"):
            recommendations.append(
                "Discretionary spending exceeds 25% of income in this snapshot; review it only if that fits your priorities and obligations."
            )

        return {
            "status": "DEFICIT" if surplus < ZERO else "BALANCED" if surplus == ZERO else "SURPLUS",
            "monthly_income": _money(income),
            "total_monthly_expenses": _money(total),
            "monthly_surplus": _money(surplus),
            "savings_rate_percent": _percent(savings_rate),
            "total_expense_ratio_percent": _percent(expense_ratio),
            "essential_expenses_total": _money(essential_total),
            "essential_expense_ratio_percent": _percent(essential_total / income * Decimal("100")),
            "discretionary_expenses_total": _money(discretionary_total),
            "discretionary_expense_ratio_percent": _percent(discretionary_ratio),
            "debt_payments": _money(debt),
            "debt_to_income_percent": _percent(debt_ratio),
            "savings_goal_monthly": _money(goal),
            "savings_goal_gap": _money(goal_gap),
            "categories": category_breakdown,
            "recommendations": recommendations,
            "xai": {
                "input_source": "user_supplied_monthly_income_and_expenses",
                "calculation_method": "category sums and ratios; no forecasts or external data",
                "heuristics": ["housing > 30% of income", "debt payments > 35% of income", "savings rate < 20%", "discretionary spending > 25% of income"],
            },
            "disclaimer": (
                "Snapshot of the values you entered, not financial advice. Category classification and "
                "budgeting heuristics are simplified and may not reflect your circumstances."
            ),
        }
