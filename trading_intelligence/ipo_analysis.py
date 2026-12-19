"""Evidence-completeness IPO diligence checklist; not an investment recommendation."""
from __future__ import annotations
from typing import Any, Mapping

_REQUIRED = (
    "exchange", "offer_price_low", "offer_price_high", "issue_size_crore",
    "fresh_issue_percent", "revenue_growth_percent", "ebitda_margin_percent",
    "debt_to_equity", "promoter_lockup_days", "use_of_proceeds_disclosed",
    "audited_financials_available", "risk_factors_disclosed",
)

def analyze_ipo_diligence(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Score disclosure-field coverage only; never issuer quality or return."""
    missing = [key for key in _REQUIRED if payload.get(key) is None]
    flags: list[dict[str, str]] = []
    def number(key: str) -> float | None:
        value = payload.get(key)
        return float(value) if value is not None else None
    low, high = number("offer_price_low"), number("offer_price_high")
    if low is not None and high is not None and high < low:
        raise ValueError("offer_price_high must be greater than or equal to offer_price_low.")
    fresh, growth = number("fresh_issue_percent"), number("revenue_growth_percent")
    margin, debt = number("ebitda_margin_percent"), number("debt_to_equity")
    lockup, size = number("promoter_lockup_days"), number("issue_size_crore")
    if fresh is not None and not 0 <= fresh <= 100:
        raise ValueError("fresh_issue_percent must be between 0 and 100.")
    if size is not None and size <= 0:
        raise ValueError("issue_size_crore must be greater than zero.")
    if lockup is not None and lockup < 0:
        raise ValueError("promoter_lockup_days cannot be negative.")
    if debt is not None and debt < 0:
        raise ValueError("debt_to_equity cannot be negative.")
    def flag(code: str, severity: str, detail: str) -> None:
        flags.append({"code": code, "severity": severity, "detail": detail})
    if growth is not None and growth < 0:
        flag("NEGATIVE_REVENUE_GROWTH", "REVIEW", "Supplied revenue growth is negative.")
    if margin is not None and margin < 0:
        flag("NEGATIVE_EBITDA_MARGIN", "REVIEW", "Supplied EBITDA margin is negative.")
    if debt is not None and debt > 2:
        flag("HIGH_DEBT_TO_EQUITY", "REVIEW", "Supplied debt/equity exceeds 2.0.")
    if lockup is not None and lockup < 180:
        flag("SHORT_PROMOTER_LOCKUP", "REVIEW", "Supplied promoter lock-up is shorter than 180 days.")
    if fresh is not None and fresh < 50:
        flag("LOW_FRESH_ISSUE_SHARE", "INFORMATION", "Less than half of the issue is fresh issue; review offer-for-sale beneficiaries.")
    for key, code, detail in (
        ("use_of_proceeds_disclosed", "USE_OF_PROCEEDS_NOT_DISCLOSED", "Use of proceeds is not marked disclosed."),
        ("audited_financials_available", "AUDITED_FINANCIALS_UNAVAILABLE", "Audited financial statements are not marked available."),
        ("risk_factors_disclosed", "RISK_FACTORS_NOT_DISCLOSED", "Risk-factor disclosure is not marked available."),
    ):
        if payload.get(key) is False:
            flag(code, "REVIEW", detail)
    coverage = round(100 * (len(_REQUIRED) - len(missing)) / len(_REQUIRED), 2)
    return {
        "symbol": str(payload.get("symbol", "")).strip().upper(),
        "exchange": payload.get("exchange"),
        "status": "REVIEW_READY" if not missing else "INSUFFICIENT_DATA",
        "disclosure_coverage_percent": coverage,
        "coverage_semantics": "Required checklist fields supplied; not issuer quality, valuation or expected return.",
        "missing_fields": missing, "risk_flags": flags,
        "source_status": "USER_SUPPLIED_UNVERIFIED",
        "required_review": [
            "Verify fields against filed prospectus and audited statements.",
            "Review valuation against comparable issuers and scenario sensitivities.",
            "Check offer-for-sale beneficiaries, dilution, lock-ups, related parties, litigation and use of proceeds.",
            "Confirm exchange allotment, listing, lot, settlement and tax rules.",
        ],
        "trading_decision": "NO_TRADE", "live_market_data": False, "broker_execution": False,
        "disclaimer": "Disclosure-completeness checklist only; not a valuation, recommendation, listing-gain probability or trade signal. Supplied evidence is unverified.",
    }
