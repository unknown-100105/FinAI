"""Informational market-data provider capability catalogue.

This is not an adapter registry and never makes network requests. Terms are
snapshot observations from official public plan pages; re-check before use.
"""
from __future__ import annotations

CATALOG_AS_OF = "2026-12-18"

_PROVIDERS = (
    {
        "id": "marketdata_app",
        "name": "Market Data",
        "official_url": "https://www.marketdata.app/docs/account/plans/free-forever/",
        "free_tier": "Free Forever",
        "price": "USD 0",
        "permanence": "Published as Free Forever; provider terms can change",
        "quota": "100 API credits/day",
        "freshness": "At least 24 hours delayed",
        "history": "Up to 1 year",
        "key_required": True,
        "real_time_free": False,
        "premium_endpoints_free": False,
        "licensing": {
            "free_plan_scope": "Personal non-professional use only",
            "commercial_use": "Personal non-professional use only under self-service terms; business use requires a separate agreement",
            "redistribution": "Explicitly prohibited under self-service plans, including API feeds, exports, shared workspaces and display to others",
            "adapter_policy": "Never use a personal free key in a shared FinAI service or expose its data to other users; use only for the account holder personal non-professional workflow",
            "terms_url": "https://www.marketdata.app/docs/account/data-policies/data-redistribution/",
            "account_terms_url": "https://www.marketdata.app/terms/",
            "data_retention": "Free-plan values may be retained only while the account is open; delete on account closure",
            "single_ip_and_account_sharing": "Single-IP and individual-account restrictions apply",
        },
        "fit": ["daily research", "historical demonstrations"],
        "limitations": ["No real-time or 15-minute data", "No premium endpoints", "Daily quota"],
    },
    {
        "id": "marketstack",
        "name": "Marketstack",
        "official_url": "https://marketstack.com/pricing/",
        "free_tier": "Free",
        "price": "USD 0",
        "permanence": "Published as Free Forever; provider terms can change",
        "quota": "100 requests/month",
        "freshness": "End-of-day",
        "history": "Up to 1 year",
        "key_required": True,
        "real_time_free": False,
        "premium_endpoints_free": False,
        "licensing": {
            "free_plan_scope": "Free plan advertises EOD data; commercial use is listed on paid plans",
            "commercial_use": "Not shown as included on free plan",
            "redistribution": "Not granted by free plan",
            "adapter_policy": "Treat as personal/internal research only unless provider confirms broader rights in writing",
            "terms_url": "https://marketstack.com/agreement",
        },
        "fit": ["low-volume equity EOD demonstrations"],
        "limitations": ["Very small monthly quota", "No intraday data on free tier", "Commercial use is advertised on paid plans"],
    },
    {
        "id": "alpha_vantage",
        "name": "Alpha Vantage",
        "official_url": "https://www.alphavantage.co/support/api-key/",
        "free_tier": "Free API key",
        "price": "USD 0",
        "permanence": "Lifetime access to a free key is advertised; usage terms can change",
        "quota": "25 requests/day for standard free usage",
        "freshness": "Real-time and 15-minute delayed US stock data are premium-only",
        "history": "Endpoint-dependent; verify the selected dataset",
        "key_required": True,
        "real_time_free": False,
        "premium_endpoints_free": False,
        "licensing": {
            "free_plan_scope": "Free key covers most datasets subject to published limits",
            "commercial_use": "Personal non-commercial use by default; other use requires a written agreement",
            "redistribution": "No general redistribution right is granted by the free key; obtain written entitlement before sharing data",
            "adapter_policy": "Keep use personal and non-commercial unless Alpha Vantage confirms another entitlement in writing; never infer redistribution rights from API access",
            "terms_url": "https://www.alphavantage.co/terms_of_service/",
        },
        "fit": ["low-volume daily research", "educational prototypes"],
        "limitations": ["Daily request cap", "Intraday US stock freshness requires paid access", "Commercial use requires separate confirmation"],
    },
)


def list_market_data_provider_options() -> dict:
    """Return a copy-safe informational catalogue; configured state is never inferred."""
    return {
        "as_of": CATALOG_AS_OF,
        "status": "INFORMATIONAL_ONLY",
        "providers_configured": False,
        "live_market_data": False,
        "providers": [
            dict(
                item,
                fit=list(item["fit"]),
                limitations=list(item["limitations"]),
                licensing=dict(item["licensing"]),
            )
            for item in _PROVIDERS
        ],
        "selection_guidance": [
            "Use local imported datasets or explicitly labelled synthetic fixtures for the zero-cost no-key path.",
            "A free tier is not synonymous with real-time data, commercial redistribution rights, or guaranteed availability.",
            "Treat every free provider key as a user secret; keep it server-side and never expose it in browser bundles or logs.",
            "Verify current provider terms, symbol coverage, regional access, retention, caching and redistribution rights before enabling an adapter.",
            "Do not persist or redistribute vendor data until the applicable license explicitly permits that use.",
            "Never treat this catalogue as evidence that a provider key is configured or that a quote is fresh.",
        ],
    }
