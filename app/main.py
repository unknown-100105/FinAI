"""FinAI API application.

The default API is intentionally keyless/offline. It exposes deterministic finance
calculators and demo research catalogs; live account, market and model data are
never fabricated.
"""
from __future__ import annotations

import re
import os
import json
from decimal import Decimal
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.rate_limit import LocalRateLimitMiddleware, configured_requests_per_minute
from app.request_body_limit import ImportBodyLimitMiddleware
from app.cyclic_research_body_limit import CyclicResearchBodyLimitMiddleware
from app.research_provenance_body_limit import ProvenanceResearchBodyLimitMiddleware
from pydantic import BaseModel, Field, FiniteFloat, StrictInt, field_validator
from paper_trading.ledger import PaperTradingLedger, LedgerError, PaperTradingPausedError, IdempotencyConflictError
from paper_trading.journal import PaperTradeJournal, PaperJournalError, PaperJournalNotFoundError
from paper_trading.risk_limits import DEFAULT_MAX_ORDER_NOTIONAL, DEFAULT_MAX_POSITION_NOTIONAL, resolve_max_order_notional, resolve_max_position_notional, format_limit

from finance_engine.engine import FinanceEngine
from finance_engine.budget import BudgetAnalyzer
from portfolio.engine import PortfolioEngine
from portfolio.allocation import analyze_allocations

from app.constants import APP_VERSION, DISCLAIMER
from llm.local_openai_compatible import generate_local_grounded_answer

app = FastAPI(
    title="FinAI",
    description="Offline-first finance education, deterministic calculators, and portfolio analysis.",
    version=APP_VERSION,
)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]
extra_origins = [
    origin.strip()
    for origin in __import__("os").environ.get("FINAI_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(ProvenanceResearchBodyLimitMiddleware, limit=128 * 1024)
app.add_middleware(CyclicResearchBodyLimitMiddleware, limit=1024 * 1024)
app.add_middleware(ImportBodyLimitMiddleware, limit=10 * 1024 * 1024)
app.add_middleware(
    LocalRateLimitMiddleware,
    limit=configured_requests_per_minute(),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(origins + extra_origins)),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    allow_credentials=False,
)

from app.models_api import router as models_router
from app.system_api import router as system_router
from app.research_portfolio_risk_api import router as research_portfolio_risk_router
from app.research_cyclic_stress_api import router as research_cyclic_stress_router
from app.research_provenance_api import router as research_provenance_router
from app.portfolio_rebalance_api import router as portfolio_rebalance_router
from app.trading_intelligence_api import router as trading_intelligence_router
from app.correlation_risk_api import router as correlation_risk_router
from app.scenario_analysis_api import router as scenario_analysis_router
from app.portfolio_workspace_api import router as portfolio_workspace_router
from app.market_data_provider_api import router as market_data_provider_router
from app.causal_risk_api import router as causal_risk_router

app.include_router(system_router)
app.include_router(models_router)
app.include_router(research_portfolio_risk_router)
app.include_router(research_cyclic_stress_router)
app.include_router(research_provenance_router)
app.include_router(portfolio_rebalance_router)
app.include_router(trading_intelligence_router)
app.include_router(correlation_risk_router)
app.include_router(scenario_analysis_router)
app.include_router(portfolio_workspace_router)
app.include_router(market_data_provider_router)
app.include_router(causal_risk_router)




class FinanceRequestModel(BaseModel):
    """Reject JSON booleans where a financial numeric field is expected.

    Python treats bool as an int subclass and Pydantic may coerce true/false to
    1/0 for ordinary numeric fields. Explicit boolean controls remain valid.
    """
    @field_validator("*", mode="before")
    @classmethod
    def reject_boolean_financial_numbers(cls, value, info):
        field = cls.model_fields.get(info.field_name)
        annotation = str(field.annotation).lower() if field is not None else ""
        if "float" in annotation or "decimal" in annotation:
            def contains_boolean(item):
                if isinstance(item, bool):
                    return True
                if isinstance(item, dict):
                    return any(contains_boolean(key) or contains_boolean(child) for key, child in item.items())
                if isinstance(item, (list, tuple, set)):
                    return any(contains_boolean(child) for child in item)
                return False
            if contains_boolean(value):
                raise ValueError("Boolean values are not valid financial numeric inputs.")
        return value


class EMIRequest(FinanceRequestModel):
    principal: FiniteFloat = Field(gt=0, le=1_000_000_000_000)
    annual_rate: FiniteFloat = Field(ge=0, le=100)
    tenure_months: int = Field(gt=0, le=600)


class SIPRequest(FinanceRequestModel):
    monthly_investment: FiniteFloat = Field(gt=0, le=1_000_000_000)
    annual_return: FiniteFloat = Field(ge=0, le=100)
    years: int = Field(gt=0, le=100)


class CompoundRequest(FinanceRequestModel):
    principal: FiniteFloat = Field(gt=0, le=1_000_000_000_000)
    annual_rate: FiniteFloat = Field(ge=0, le=100)
    years: int = Field(gt=0, le=100)
    compounding_frequency: Literal[1, 2, 4, 12, 365] = 12


class BudgetExpenses(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    housing: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    utilities: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    groceries: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    transport: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    healthcare: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    insurance: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    debt_payments: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    education: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    entertainment: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    subscriptions: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    other: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)


class BudgetRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    monthly_income: float = Field(gt=0, le=1_000_000_000, allow_inf_nan=False)
    monthly_savings_goal: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    monthly_expenses: BudgetExpenses = Field(default_factory=BudgetExpenses)


class PortfolioPosition(FinanceRequestModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: FiniteFloat = Field(ge=0, le=1_000_000_000)
    current_price: FiniteFloat = Field(ge=0, le=1_000_000_000)
    # Total cost basis for the position, not cost per unit.
    cost_basis: Optional[FiniteFloat] = Field(default=None, ge=0, le=1_000_000_000_000)
    sector: Optional[str] = Field(default=None, max_length=80)
    asset_class: Optional[str] = Field(default=None, max_length=80)


class PortfolioRequest(FinanceRequestModel):
    assets: list[PortfolioPosition] = Field(min_length=1, max_length=100)
    periodic_returns: Optional[list[FiniteFloat]] = Field(default=None, min_length=2, max_length=5000)
    risk_free_rate_annual: FiniteFloat = Field(default=0.0, ge=0, le=1)
    periods_per_year: int = Field(default=252, gt=0, le=366)


class StressTestAsset(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    name: str = Field(min_length=1, max_length=80)
    quantity: FiniteFloat = Field(ge=0, le=1_000_000_000)
    current_price: FiniteFloat = Field(ge=0, le=1_000_000_000)
    sector: Optional[str] = Field(default=None, max_length=80)
    asset_class: Optional[str] = Field(default=None, max_length=80)


class PortfolioStressRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    scenario_name: str = Field(min_length=1, max_length=80)
    assets: list[StressTestAsset] = Field(min_length=1, max_length=100)
    market_shock_percent: FiniteFloat = Field(default=0, ge=-100, le=100)
    sector_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)
    asset_class_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)
    holding_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)


class ReversePortfolioStressRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    scenario_name: str = Field(default="Reverse stress", min_length=1, max_length=80)
    target_loss_percent: FiniteFloat = Field(ge=0, le=100)
    assets: list[StressTestAsset] = Field(min_length=1, max_length=100)
    market_shock_bounds: list[FiniteFloat] = Field(default_factory=lambda: [-100.0, 100.0], min_length=2, max_length=2)
    sector_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)
    asset_class_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)
    holding_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)


class PaperSuitabilityEvidence(FinanceRequestModel):
    """Caller-supplied research evidence checked again inside the ledger transaction."""
    model_config = {"extra": "forbid"}
    strategy_id: str = Field(min_length=1, max_length=128)
    observed_at: Optional[str] = Field(default=None, min_length=19, max_length=64)
    max_age_seconds: FiniteFloat = Field(default=300, ge=0, le=86400)
    gross_edge_bps: FiniteFloat = Field(ge=-100000, le=100000)
    fee_bps: FiniteFloat = Field(default=0, ge=0, le=100000)
    slippage_bps: FiniteFloat = Field(default=0, ge=0, le=100000)
    other_cost_bps: FiniteFloat = Field(default=0, ge=0, le=100000)
    risk_required: FiniteFloat = Field(default=0, ge=0, le=1e12)
    risk_available: FiniteFloat = Field(default=0, ge=0, le=1e12)
    required_metadata: list[str] = Field(default_factory=list, max_length=32)
    available_metadata: list[str] = Field(default_factory=list, max_length=32)
    event_context_required: bool = False
    event_context_available: bool = False
    event_context_observed_at: Optional[str] = Field(default=None, min_length=19, max_length=64)
    max_event_context_age_seconds: FiniteFloat = Field(default=900, gt=0, le=86400)
    minimum_net_edge_bps: FiniteFloat = Field(default=0, ge=0, le=100000)
    kill_switch_active: bool = False
    current_drawdown_percent: FiniteFloat = Field(default=0, ge=0, le=100)
    max_drawdown_percent: FiniteFloat = Field(default=100, ge=0, le=100)
    confidence_score: Optional[FiniteFloat] = Field(default=None, ge=0, le=1)
    minimum_confidence: FiniteFloat = Field(default=0, ge=0, le=1)


class PaperOrderRequest(FinanceRequestModel):
    symbol: str = Field(min_length=1, max_length=16)
    side: Literal["BUY", "SELL"]
    quantity: Decimal = Field(gt=0, le=Decimal("1000000000"))
    price: Decimal = Field(gt=0, le=Decimal("1000000000"))
    fee_rate: Decimal = Field(default=Decimal("0.001"), ge=0, le=Decimal("0.02"))
    client_order_id: Optional[str] = Field(default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._:-]+$")
    sector: Optional[str] = Field(default=None, min_length=1, max_length=80)
    issuer: Optional[str] = Field(default=None, min_length=1, max_length=80)
    stop_price: Optional[Decimal] = Field(default=None, gt=0, le=Decimal("1000000000000"))
    suitability: Optional[PaperSuitabilityEvidence] = None


class PaperSuitabilityGatedOrderRequest(PaperOrderRequest):
    client_order_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._:-]+$")
    suitability: PaperSuitabilityEvidence


class PaperStopRiskBudgetRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    max_open_stop_risk: Decimal = Field(ge=0, le=Decimal("1000000000000"))


class PaperRiskBudgetCandidate(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    symbol: str = Field(min_length=1, max_length=24)
    entry_price: FiniteFloat = Field(gt=0, le=1e12)
    stop_price: FiniteFloat = Field(gt=0, le=1e12)
    expected_edge_bps: FiniteFloat = Field(ge=-10000, le=100000)
    estimated_cost_bps: FiniteFloat = Field(default=0, ge=0, le=10000)
    confidence: FiniteFloat = Field(default=0, ge=0, le=1)
    # Optional execution-quality gates are forwarded to the shared allocator.
    # They are caller-supplied estimates, not authenticated live quotes.
    observed_spread_bps: Optional[FiniteFloat] = Field(default=None, ge=0, le=10000)
    max_spread_bps: Optional[FiniteFloat] = Field(default=None, gt=0, le=10000)
    stop_execution_cost_bps: FiniteFloat = Field(default=0, ge=0, le=10000)
    # Optional candidate market-data quality metadata. Strict freshness is
    # enabled at request level so legacy paper-preview callers remain compatible.
    data_status: Literal["VALID", "STALE", "MISSING", "UNAVAILABLE"] = "VALID"
    observed_at: Optional[str] = Field(default=None, min_length=19, max_length=64)
    max_data_age_seconds: FiniteFloat = Field(default=300, gt=0, le=86400)
    # Candidate-specific cap can only tighten the request-wide ceiling.
    max_position_percent: Optional[FiniteFloat] = Field(default=None, gt=0, le=100)
    # Classifications are user-supplied; required when the corresponding persisted cap is active.
    sector: Optional[str] = Field(default=None, min_length=1, max_length=80)
    issuer: Optional[str] = Field(default=None, min_length=1, max_length=80)


class PaperRiskBudgetPreviewRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    portfolio_risk_percent: FiniteFloat = Field(gt=0, le=10)
    # Deprecated compatibility assertion. The endpoint derives open risk from
    # the persisted ledger and rejects a caller value that disagrees with it.
    open_risk_amount: Optional[FiniteFloat] = Field(default=None, ge=0, le=1e12)
    max_position_percent: FiniteFloat = Field(default=20, gt=0, le=100)
    require_freshness_metadata: bool = Field(default=False, strict=True)
    candidates: list[PaperRiskBudgetCandidate] = Field(min_length=1, max_length=100)


class PaperResetRequest(FinanceRequestModel):
    confirm: bool = False


class PaperControlRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    enabled: bool
    confirm: bool = False
    reason: str = Field(default="", max_length=160)


class PaperDrawdownGuardRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    max_drawdown_percent: FiniteFloat = Field(ge=0, le=100)

class PaperConcentrationLimitsRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    max_sector_exposure_percent: FiniteFloat = Field(ge=0, le=100)
    max_issuer_exposure_percent: FiniteFloat = Field(ge=0, le=100)


class PaperInstrumentMetadataRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    symbol: str = Field(min_length=1, max_length=16)
    sector: Optional[str] = Field(default=None, min_length=1, max_length=80)
    issuer: Optional[str] = Field(default=None, min_length=1, max_length=80)



class PaperMarkToMarketRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    prices: dict[str, Decimal] = Field(default_factory=dict, max_length=100)


class PaperDrawdownAcknowledgeRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    confirm: bool = False


class PaperImportRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    snapshot: dict[str, Any]
    confirm: bool = False


class PaperJournalCreateRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    order_ids: list[StrictInt] = Field(min_length=1, max_length=20)
    strategy_id: str = Field(default="manual", min_length=1, max_length=48, pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$")
    setup: str = Field(default="", max_length=80)
    thesis: str = Field(default="", max_length=2000)
    entry_reason: str = Field(default="", max_length=1000)
    exit_reason: str = Field(default="", max_length=500)
    emotional_state: str = Field(default="", max_length=120)
    lesson: str = Field(default="", max_length=2000)
    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list, max_length=8)


class PaperJournalUpdateRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    order_ids: list[StrictInt] | None = Field(default=None, min_length=1, max_length=20)
    strategy_id: str | None = Field(default=None, min_length=1, max_length=48, pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$")
    setup: str | None = Field(default=None, max_length=80)
    thesis: str | None = Field(default=None, max_length=2000)
    entry_reason: str | None = Field(default=None, max_length=1000)
    exit_reason: str | None = Field(default=None, max_length=500)
    emotional_state: str | None = Field(default=None, max_length=120)
    lesson: str | None = Field(default=None, max_length=2000)
    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] | None = Field(default=None, max_length=8)


class ChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="English", max_length=40)
    persona: Literal["neutral", "encouraging", "strict", "hype", "stern"] = "neutral"


class KnowledgeSearchRequest(BaseModel):
    model_config = {"extra": "forbid"}
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)

class ConceptAnalysisRequest(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(min_length=1, max_length=4000)
    mode: Literal["english", "multilingual"] = "multilingual"
    top_k: int = Field(default=8, ge=1, le=20)


def _get_knowledge_retriever():
    cached = getattr(app.state, "knowledge_retriever", None)
    if cached is not None:
        return cached

    from rag.hybrid_retriever import HybridRetriever

    embedding_adapter = None
    try:
        from llm.device_policy import resolve_embedding_device
        from llm.qwen_embedding_adapter import QwenEmbeddingAdapter

        embedding_adapter = QwenEmbeddingAdapter(
            device=resolve_embedding_device(),
            max_seq_length=640,
        )
    except ImportError:
        # Core API remains keyless and can use FTS5 without the model runtime.
        embedding_adapter = None

    retriever = HybridRetriever(
        db_path=os.environ.get("FINAI_RAG_DB_PATH", "data/rag/finai_rag.db"),
        faiss_index_path=os.environ.get(
            "FINAI_RAG_FAISS_INDEX_PATH",
            "data/rag/embeddings/finai_rag.faiss",
        ),
        document_ids_path=os.environ.get(
            "FINAI_RAG_DOCUMENT_IDS_PATH",
            "data/rag/embeddings/document_ids.npy",
        ),
        embedding_adapter=embedding_adapter,
    )
    app.state.knowledge_retriever = retriever
    return retriever


RESOURCE_CATALOG = [
    {"id": "foundations", "title": "Financial foundations", "description": "Money, inflation, banking, central banks, interest rates and financial literacy."},
    {"id": "markets", "title": "Markets and trading", "description": "Exchanges, order books, price discovery, indices and market microstructure."},
    {"id": "fixed-income", "title": "Fixed income", "description": "Bonds, coupons, yields, duration, yield curves, T-bills and repo."},
    {"id": "funds", "title": "Funds and investments", "description": "Mutual funds, NAV, SIP, ETFs, REITs, InvITs, PMS and AIFs."},
    {"id": "derivatives", "title": "Derivatives", "description": "Futures, options, forwards, swaps, margin, MTM and hedging."},
    {"id": "portfolio", "title": "Portfolio management", "description": "Allocation, diversification, correlation, volatility, drawdown and rebalancing."},
    {"id": "valuation", "title": "Valuation", "description": "P/E, P/B, EV/EBITDA, discounted cash flow and assumptions."},
    {"id": "personal-finance", "title": "Personal finance", "description": "Budgeting, emergency funds, loans, credit scores, insurance and retirement."},
    {"id": "india-regulation", "title": "Indian regulation", "description": "SEBI, RBI, FEMA, LODR, ICDR, investor protection and compliance."},
    {"id": "tax", "title": "Tax", "description": "Income tax, TDS, AIS, capital gains, VDA and tax planning basics."},
    {"id": "crypto", "title": "Crypto and blockchain", "description": "Wallets, consensus, tokens, smart contracts, stablecoins and DeFi risks."},
    {"id": "corporate-finance", "title": "Corporate finance", "description": "Capital structure, cost of capital, dividends, buybacks, IPOs and fundraising."},
    {"id": "accounting", "title": "Accounting", "description": "Balance sheets, P&L, cash flow, working capital, ratios and statements."},
]

COMPLIANCE_CATALOG = [
    {"name": "SEBI Investor", "scope": "Investor education and investor protection", "url": "https://investor.sebi.gov.in/"},
    {"name": "Reserve Bank of India", "scope": "Banking, payments, monetary policy and financial education", "url": "https://www.rbi.org.in/"},
    {"name": "National Stock Exchange", "scope": "Market education and exchange information", "url": "https://www.nseindia.com/learn"},
    {"name": "Income Tax Department", "scope": "Official income tax information and filing portal", "url": "https://www.incometax.gov.in/iec/foportal/"},
    {"name": "PFRDA", "scope": "Pension and National Pension System information", "url": "https://pfrda.org.in/"},
    {"name": "GST Portal", "scope": "Goods and Services Tax portal and taxpayer guidance", "url": "https://www.gst.gov.in/"},
]

INVESTMENT_ROUTES = [
    {"id": "sip", "title": "SIP projection", "endpoint": "/api/v1/finance/sip", "description": "Estimate future value of a recurring monthly investment."},
    {"id": "emi", "title": "Loan EMI", "endpoint": "/api/v1/finance/emi", "description": "Calculate monthly installment, total repayment and total interest."},
    {"id": "compound", "title": "Compound interest", "endpoint": "/api/v1/finance/compound-interest", "description": "Project a lump sum under a chosen compounding frequency."},
    {"id": "portfolio", "title": "Portfolio analysis", "endpoint": "/api/v1/portfolio/analyze", "description": "Calculate valuation, P/L, weights and concentration from user-supplied holdings."},
]

OFFLINE_KNOWLEDGE = {
    "emi": "EMI (equated monthly instalment) is a fixed monthly payment that combines interest and principal. For a fixed-rate amortizing loan, the payment depends on principal, monthly interest rate and number of payments. Use FinAI's EMI calculator to compare assumptions; lender fees and rate resets may not be included.",
    "sip": "A SIP is a way to invest a fixed amount at regular intervals. A calculator projection assumes a constant return, but actual market returns vary and are not guaranteed. Contributions, fees, taxes and timing affect outcomes.",
    "compound": "Compound interest means returns are calculated on the principal plus accumulated interest. A projection is sensitive to rate, time and compounding frequency; it is not a forecast of actual returns.",
    "inflation": "Inflation is a sustained increase in the general price level, reducing purchasing power. Compare nominal returns with inflation and consider taxes and costs before interpreting real returns.",
    "diversification": "Diversification spreads exposure across assets or risk factors. It can reduce concentration risk, but does not eliminate losses, especially when markets move together.",
    "mutual fund": "A mutual fund pools investors' money and follows a stated investment mandate. Review the scheme documents, costs, riskometer, holdings, benchmark, liquidity and tax treatment before investing.",
    "portfolio": "Portfolio risk depends on position sizes, asset relationships, liquidity and your time horizon. FinAI can calculate weights and concentration from supplied holdings; without a price feed it cannot update market values.",
    "budget": "A budget compares income with spending, savings and debt obligations. Start with actual transactions, separate essential and discretionary expenses, and set a realistic savings target rather than relying on estimates.",
    "credit score": "A credit score summarizes credit-history information. Paying on time, keeping borrowing manageable and checking reports for errors may help maintain a healthy profile; scoring methods differ by bureau and lender.",
    "tax": "Tax treatment depends on current rules, asset type, holding period, residency and other facts. Use official government sources and a qualified tax professional for decisions; this offline knowledge base is not a current tax-law source.",
    "bond": "A bond is a debt instrument. Its price can move as yields, credit risk, liquidity and expectations change. Duration is a measure of sensitivity to yield changes, not a guarantee of price behavior.",
    "stock": "A share represents ownership in a company. Stock value can reflect earnings, growth, valuation, risk, liquidity and market expectations; price movements are uncertain.",
    "insurance": "Insurance transfers specified risks in exchange for a premium, subject to policy terms, exclusions and limits. Compare coverage and exclusions, not only premiums.",
}


def _money(value: float) -> str:
    return f"₹{value:,.2f}"


def _parse_sip_text(text: str) -> dict[str, Optional[float]]:
    amount_match = re.search(r"(?<!\d)(\d[\d,]*(?:\.\d+)?)\s*(crore|cr|lakh|lac|k)?", text, re.IGNORECASE)
    rate_match = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    years_match = re.search(r"(\d+)\s*(?:years?|yrs?)", text, re.IGNORECASE)
    amount = None
    if amount_match:
        amount = float(amount_match.group(1).replace(",", ""))
        unit = (amount_match.group(2) or "").lower()
        amount *= {"crore": 10_000_000, "cr": 10_000_000, "lakh": 100_000, "lac": 100_000, "k": 1_000}.get(unit, 1)
    return {
        "monthly_investment": amount,
        "annual_return": float(rate_match.group(1)) if rate_match else None,
        "years": int(years_match.group(1)) if years_match else None,
    }


_paper_ledger: Optional[PaperTradingLedger] = None
_paper_journal: Optional[PaperTradeJournal] = None


def get_paper_ledger() -> PaperTradingLedger:
    global _paper_ledger
    if _paper_ledger is None:
        db_path = os.environ.get("FINAI_PAPER_DB", "data/paper_trading.sqlite3")
        order_limit = resolve_max_order_notional(os.environ.get("FINAI_PAPER_MAX_ORDER_NOTIONAL"))
        position_limit = resolve_max_position_notional(os.environ.get("FINAI_PAPER_MAX_POSITION_NOTIONAL"))
        _paper_ledger = PaperTradingLedger(db_path, max_order_notional=order_limit, max_position_notional=position_limit)
    return _paper_ledger


def get_paper_journal() -> PaperTradeJournal:
    global _paper_journal
    ledger_path = get_paper_ledger().db_path
    if _paper_journal is None or _paper_journal.db_path != ledger_path:
        _paper_journal = PaperTradeJournal(ledger_path)
    return _paper_journal


def _offline_chat(text: str, language: str, persona: str) -> dict[str, Any]:
    from finai_intelligence.multilingual_finance import (
        handle_financial_chat,
        localized_disclaimer,
        localized_knowledge_answer,
        localized_offline_fallback,
        resolve_language,
    )

    query = text.strip()
    lower = query.lower()
    if not query:
        return {"status": "EMPTY", "intent": "UNKNOWN", "response": "Please enter a question.", "result": None}

    resolved_language = resolve_language(query, language)
    multilingual_result = handle_financial_chat(query, resolved_language)
    if multilingual_result is not None:
        return multilingual_result

    localized_knowledge = localized_knowledge_answer(query, resolved_language)
    if localized_knowledge is not None:
        topic, answer = localized_knowledge
        return {
            "status": "OFFLINE_ANSWER",
            "intent": "FINANCIAL_EDUCATION",
            "response": answer,
            "result": None,
            "source": "offline_knowledge_cards",
            "topic": topic,
            "response_language": resolved_language,
            "disclaimer": localized_disclaimer(resolved_language),
        }

    if re.search(r"\b(emi|loan instalment|loan installment|monthly repayment)\b", lower):
        from finance_engine.emi_service import EMIService
        calculation = EMIService().process(query)
        result = calculation.get("result")
        if result:
            message = (
                f"Monthly EMI: {_money(result['monthly_emi'])}. Total repayment: "
                f"{_money(result['total_payment'])}. Total interest: {_money(result['total_interest'])}."
            )
        else:
            message = calculation.get("message", "Please provide loan amount, annual interest rate and tenure.")
        return {"status": calculation.get("status", "UNAVAILABLE"), "intent": "EMI_QUERY", "response": message, "result": result, "source": "deterministic_finance_engine", "disclaimer": DISCLAIMER}

    if re.search(r"\b(sip|systematic investment)\b", lower):
        params = _parse_sip_text(query)
        missing = [key for key, value in params.items() if value is None]
        if missing:
            message = "For a SIP projection, provide monthly amount, expected annual return (%) and duration in years. Example: SIP ₹5,000 at 12% for 10 years."
            return {"status": "MISSING_PARAMETERS", "intent": "SIP_QUERY", "response": message, "result": None, "parameters": params, "disclaimer": DISCLAIMER}
        if params["monthly_investment"] <= 0 or params["annual_return"] < 0 or params["years"] <= 0:
            return {"status": "INVALID_PARAMETERS", "intent": "SIP_QUERY", "response": "Please enter a positive monthly amount and duration, and a non-negative return assumption.", "result": None, "disclaimer": DISCLAIMER}
        result = asdict(FinanceEngine.calculate_sip(**params))
        message = f"Projected value: {_money(result['estimated_value'])}; invested: {_money(result['total_invested'])}; projected profit: {_money(result['estimated_profit'])}."
        return {"status": "CALCULATED", "intent": "SIP_QUERY", "response": message, "result": result, "source": "deterministic_finance_engine", "disclaimer": DISCLAIMER}

    if re.search(r"\b(compound interest|compounding)\b", lower):
        from finance_engine.interest_service import InterestService
        calculation = InterestService().process(query)
        result = calculation.get("result")
        if result:
            message = f"Projected value: {_money(result['final_amount'])}; total interest: {_money(result['total_interest'])}."
        else:
            message = calculation.get("message", "Please provide principal, annual rate and duration.")
        return {"status": calculation.get("status", "UNAVAILABLE"), "intent": "INTEREST_QUERY", "response": message, "result": result, "source": "deterministic_finance_engine", "disclaimer": DISCLAIMER}

    for topic, answer in OFFLINE_KNOWLEDGE.items():
        if topic in lower:
            return {"status": "OFFLINE_ANSWER", "intent": "FINANCIAL_EDUCATION", "response": answer, "result": None, "source": "offline_knowledge_cards", "disclaimer": DISCLAIMER}

    response = (
        localized_offline_fallback(resolved_language)
        if resolved_language != "en"
        else
        "FinAI is running in offline demo mode. I can explain common finance concepts and "
        "calculate EMI, SIP and compound-interest projections, or analyze holdings you provide. "
        "Live market feeds, connected bank accounts and configured language models are not available "
        "in this build. Try a question such as “What is diversification?” or open the calculators."
    )
    return {
        "status": "OFFLINE_FALLBACK",
        "intent": "GENERAL_FINANCE",
        "response": response,
        "result": None,
        "source": "offline_fallback",
        "response_language": resolved_language,
        "disclaimer": localized_disclaimer(resolved_language),
    }


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "FinAI", "version": APP_VERSION, "docs": "/docs", "health": "/health"}


@app.get("/health")
@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "offline_demo", "version": APP_VERSION}


def _get_chat_knowledge_retriever():
    """Build a cached lexical-only retriever for chat; never auto-load embeddings."""
    cached = getattr(app.state, "chat_knowledge_retriever", None)
    if cached is not None:
        return cached
    from rag.hybrid_retriever import HybridRetriever

    retriever = HybridRetriever(
        db_path=os.environ.get("FINAI_RAG_DB_PATH", "data/rag/finai_rag.db"),
        faiss_index_path=os.environ.get(
            "FINAI_RAG_FAISS_INDEX_PATH",
            "data/rag/embeddings/finai_rag.faiss",
        ),
        document_ids_path=os.environ.get(
            "FINAI_RAG_DOCUMENT_IDS_PATH",
            "data/rag/embeddings/document_ids.npy",
        ),
        embedding_adapter=None,
    )
    app.state.chat_knowledge_retriever = retriever
    return retriever


def _chat_with_local_rag_fallback(text: str, language: str, persona: str) -> dict[str, Any]:
    """Run deterministic intents first, then optional local generation with retrieved evidence."""
    fallback = _offline_chat(text, language, persona)
    if fallback.get("status") != "OFFLINE_FALLBACK":
        # Deterministic calculators and offline finance cards remain authoritative.
        return fallback

    retrieved_at = datetime.now(timezone.utc)
    documents = []
    retrieval_error = False
    try:
        documents = _get_chat_knowledge_retriever().retrieve(text, top_k=3)
    except Exception:
        # A missing/unavailable RAG index must not prevent configured local chat.
        retrieval_error = True

    from rag.temporal_metadata import assess_document_temporal

    formatted: list[dict[str, Any]] = []
    response_lines = [
        "I found these excerpts in FinAI's local knowledge corpus. They are retrieved text, not a synthesized answer; please verify the sources. Freshness labels use unverified corpus dates."
    ]
    for index, doc in enumerate(documents or [], start=1):
        excerpt = getattr(doc, "text", "")
        if not isinstance(excerpt, str) or not excerpt.strip():
            continue
        title = getattr(doc, "title", "") or getattr(doc, "source", "") or "Retrieved excerpt"
        title = title.strip()[:200] if isinstance(title, str) else "Retrieved excerpt"
        raw_url = getattr(doc, "url", None)
        source_url = raw_url if isinstance(raw_url, str) and raw_url.lower().startswith("https://") else None
        provenance = _knowledge_evidence_provenance(doc, retrieved_at)
        temporal = getattr(doc, "temporal", None) or assess_document_temporal(getattr(doc, "date", None), as_of=retrieved_at)
        item = {
            "document_id": getattr(doc, "document_id", None),
            "title": title or "Retrieved excerpt",
            "source": getattr(doc, "source", "") or "",
            "date": getattr(doc, "date", "") or "",
            "url": source_url,
            "text": excerpt,
            "lexical_score": getattr(doc, "lexical_score", None),
            "semantic_score": getattr(doc, "semantic_score", None),
            "fused_score": getattr(doc, "fused_score", 0.0),
            "retrieval_method": getattr(doc, "retrieval_method", "lexical_rrf"),
            "retrieval_warning": getattr(doc, "retrieval_warning", None),
            "provenance": provenance,
            "temporal": temporal,
        }
        formatted.append(item)
        age = temporal.get("age_days")
        age_label = "age unknown" if not isinstance(age, (int, float)) else (f"{abs(age):.0f} days in future" if age < 0 else f"{age:.0f} days old")
        response_lines.append(f"\n\n[{index}] {item['title']} · {temporal['freshness_state']} · {age_label}\n{excerpt[:1_200].strip()}")
        if source_url:
            response_lines.append(f"Source: {source_url}")
        if provenance:
            response_lines.append(f"Evidence ID: {provenance['evidence_id']} · SHA-256: {provenance['content_sha256']}")

    local_result = generate_local_grounded_answer(
        user_text=text,
        language=language,
        persona=persona,
        evidence=formatted,
    )
    if local_result.get("status") == "GENERATED_LOCAL":
        rag_payload = None
        if formatted:
            rag_payload = {
                "query": text,
                "retrieval_method": formatted[0]["retrieval_method"],
                "retrieval_warning": formatted[0]["retrieval_warning"],
                "evidence_count": len(formatted),
                "documents": formatted,
            }
        return {
            **fallback,
            "status": "GENERATED_LOCAL",
            "intent": "FINANCIAL_EDUCATION",
            "source": "local_openai_compatible_model",
            "response": local_result["response"],
            "result": None,
            "model": {
                "provider": local_result["provider"],
                "model_id": local_result["model_id"],
                "api_key_required": False,
            },
            "rag": rag_payload,
            "retrieval_status": "UNAVAILABLE" if retrieval_error else ("RETRIEVED" if formatted else "NO_MATCH"),
            "disclaimer": (
                "Generated by an operator-configured local language model. Retrieved excerpts are shown as evidence "
                "when available, but model output is not independently fact-verified. Current prices, rules, rates and "
                "personalized investment advice are not provided. Deterministic calculations remain authoritative."
            ),
        }

    from finai_intelligence.multilingual_finance import (
        localized_disclaimer,
        resolve_language,
        localized_offline_fallback,
    )
    language_code = resolve_language(text, language)
    if language_code != "en":
        # Do not return English-only retrieved excerpts as though they answered
        # a non-English query. Without a verified local generation, fail closed
        # to the localized offline capability boundary.
        return {
            **fallback,
            "response": localized_offline_fallback(language_code),
            "response_language": language_code,
            "local_model_status": local_result.get("status", "UNAVAILABLE"),
            "retrieval_status": "AVAILABLE_BUT_NOT_LOCALIZED" if formatted else ("UNAVAILABLE" if retrieval_error else "NO_MATCH"),
            "disclaimer": localized_disclaimer(language_code),
        }

    if not formatted:
        return {
            **fallback,
            "local_model_status": local_result.get("status", "UNAVAILABLE"),
            "retrieval_status": "UNAVAILABLE" if retrieval_error else "NO_MATCH",
        }

    method = formatted[0]["retrieval_method"]
    warning = formatted[0]["retrieval_warning"]
    return {
        **fallback,
        "status": "RAG_RETRIEVED",
        "intent": "FINANCIAL_EDUCATION",
        "source": "local_rag_excerpt",
        "response": "".join(response_lines),
        "result": None,
        "local_model_status": local_result.get("status", "UNAVAILABLE"),
        "rag": {
            "query": text,
            "retrieval_method": method,
            "retrieval_warning": warning,
            "evidence_count": len(formatted),
            "documents": formatted,
        },
        "disclaimer": "Retrieved local corpus excerpts only. Corpus dates are unverified metadata and freshness is a heuristic; this is not a generated or personalized financial answer. Verify sources and current rules.",
    }

@app.post("/api/v1/chat")
def chat(payload: ChatRequest) -> dict[str, Any]:
    from finai_intelligence.multilingual_finance import language_label, resolve_language

    timestamp = datetime.now(timezone.utc).isoformat()
    language_code = resolve_language(payload.text, payload.language)
    response = _chat_with_local_rag_fallback(
        payload.text,
        language_label(language_code),
        payload.persona,
    )
    return {
        "timestamp": timestamp,
        "response_language": language_code,
        **response,
    }


@app.post("/api/v1/finance/emi")
def calculate_emi(payload: EMIRequest) -> dict[str, Any]:
    result = FinanceEngine.calculate_emi(payload.principal, payload.annual_rate, payload.tenure_months)
    return {"status": "CALCULATED", "result": asdict(result), "disclaimer": DISCLAIMER}


@app.post("/api/v1/finance/sip")
def calculate_sip(payload: SIPRequest) -> dict[str, Any]:
    result = FinanceEngine.calculate_sip(payload.monthly_investment, payload.annual_return, payload.years)
    return {"status": "CALCULATED", "result": asdict(result), "disclaimer": DISCLAIMER}


@app.post("/api/v1/finance/compound-interest")
def calculate_compound(payload: CompoundRequest) -> dict[str, Any]:
    result = FinanceEngine.calculate_compound_interest(payload.principal, payload.annual_rate, payload.years, payload.compounding_frequency)
    return {"status": "CALCULATED", "result": asdict(result), "disclaimer": DISCLAIMER}


@app.post("/api/v1/finance/budget")
def analyze_budget(payload: BudgetRequest) -> dict[str, Any]:
    result = BudgetAnalyzer.analyze(
        payload.monthly_income,
        payload.monthly_expenses.model_dump(),
        payload.monthly_savings_goal,
    )
    return {"status": "ANALYZED", "result": result, "disclaimer": result["disclaimer"]}


@app.post("/api/v1/portfolio/analyze")
def analyze_portfolio(payload: PortfolioRequest) -> dict[str, Any]:
    assets = [asset.model_dump() for asset in payload.assets]
    engine = PortfolioEngine()
    valuation = engine.valuation(assets)
    concentration = engine.concentration(valuation)
    historical_risk = None
    if payload.periodic_returns:
        volatility = engine.annualized_volatility(payload.periodic_returns, payload.periods_per_year)
        drawdown = engine.maximum_drawdown(payload.periodic_returns)
        try:
            sharpe = engine.sharpe_ratio(payload.periodic_returns, payload.risk_free_rate_annual, payload.periods_per_year)
        except ValueError:
            sharpe = None
        var_95 = engine.historical_var_cvar(payload.periodic_returns, 0.95)
        var_99 = engine.historical_var_cvar(payload.periodic_returns, 0.99)
        historical_risk = {
            "observations": len(payload.periodic_returns),
            "historical_var_95_percent": var_95["var_percent"],
            "historical_cvar_95_percent": var_95["cvar_percent"],
            "historical_var_99_percent": var_99["var_percent"],
            "historical_cvar_99_percent": var_99["cvar_percent"],
            "tail_observations_95": var_95["tail_observations"],
            "tail_observations_99": var_99["tail_observations"],
            "risk_measure_method": var_95["method"],
            "sample_warning": ("Fewer than 100 observations: 95% tail has at most 5 observations and 99% tail at most 1; estimates are sample-sensitive." if len(payload.periodic_returns) < 100 else "Fewer than 1,000 observations: 99% tail has at most 10 observations; estimates are sample-sensitive." if len(payload.periodic_returns) < 1000 else None),
            "periods_per_year": payload.periods_per_year,
            "annualized_volatility_percent": volatility,
            "sharpe_ratio": sharpe,
            "maximum_drawdown_percent": drawdown,
            "risk_free_rate_annual": payload.risk_free_rate_annual,
            "source": "user_supplied_return_series",
        }
    try:
        allocation = analyze_allocations(assets)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {
        "status": "ANALYZED",
        "valuation": valuation,
        "concentration": concentration,
        "allocation": allocation,
        "historical_risk": historical_risk,
        "xai": {
            "valuation_source": "user_supplied_holdings",
            "concentration_source": "derived_from_current_holdings",
            "allocation_source": "user_supplied_sector_and_asset_class_labels",
            "historical_risk_source": "user_supplied_return_series" if historical_risk else None,
            "limitations": ["No live prices are fetched.", "Returns are not forecast.", "Metrics describe only the supplied inputs.", "Sector and asset-class labels are user supplied and not externally verified."],
        },
        "disclaimer": DISCLAIMER,
    }


@app.post("/api/v1/portfolio/stress-test")
def stress_test_portfolio(payload: PortfolioStressRequest) -> dict[str, Any]:
    from portfolio.stress_test import run_stress_test
    try:
        result = run_stress_test(
            assets=[asset.model_dump() for asset in payload.assets],
            scenario_name=payload.scenario_name,
            market_shock_percent=payload.market_shock_percent,
            sector_shocks=payload.sector_shocks,
            asset_class_shocks=payload.asset_class_shocks,
            holding_shocks=payload.holding_shocks,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "ANALYZED", **result, "disclaimer": DISCLAIMER}


@app.post("/api/v1/portfolio/reverse-stress-test")
def reverse_stress_portfolio(payload: ReversePortfolioStressRequest) -> dict[str, Any]:
    """Feature-flagged inverse stress solver; disabled by default."""
    if os.environ.get("FINAI_ENABLE_REVERSE_STRESS", "").strip().lower() not in {"1", "true", "yes"}:
        raise HTTPException(status_code=404, detail={"code": "FEATURE_DISABLED", "feature": "reverse_stress"})
    from research.portfolio_risk import reverse_stress_test
    try:
        result = reverse_stress_test(
            assets=[asset.model_dump() for asset in payload.assets],
            target_loss_percent=payload.target_loss_percent,
            scenario_name=payload.scenario_name,
            sector_shocks=payload.sector_shocks,
            asset_class_shocks=payload.asset_class_shocks,
            holding_shocks=payload.holding_shocks,
            market_shock_bounds=tuple(payload.market_shock_bounds),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "SOLVED", **result, "disclaimer": DISCLAIMER}


class PaperPositionStopRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    stop_price: FiniteFloat = Field(gt=0, le=1e12)

class PaperPositionMultiplierRequest(FinanceRequestModel):
    model_config = {"extra": "forbid"}
    multiplier: FiniteFloat = Field(gt=0, le=1_000_000)


@app.get("/api/v1/paper-trading/risk/stop-summary")
def paper_position_stop_summary() -> dict[str, Any]:
    """Summarize protective-stop risk from persisted paper-ledger positions."""
    return get_paper_ledger().open_position_stop_risk()


@app.get("/api/v1/paper-trading/risk/stop-budget")
def paper_stop_risk_budget_status() -> dict[str, Any]:
    """Return the persisted aggregate stop-risk budget and current completeness."""
    return get_paper_ledger().stop_risk_budget_status()


@app.put("/api/v1/paper-trading/risk/stop-budget")
def paper_stop_risk_budget_configure(payload: PaperStopRiskBudgetRequest) -> dict[str, Any]:
    """Configure the maximum aggregate INR stop-risk allowed for paper BUYs."""
    try:
        return get_paper_ledger().configure_stop_risk_budget(payload.max_open_stop_risk)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

@app.put("/api/v1/paper-trading/positions/{symbol}/multiplier")
def paper_position_multiplier_set(symbol: str, payload: PaperPositionMultiplierRequest) -> dict[str, Any]:
    """Persist a user-supplied contract multiplier used by stop-risk reporting."""
    try:
        result = get_paper_ledger().set_position_multiplier(symbol, payload.multiplier)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "UPDATED", "contract": result, "risk": get_paper_ledger().open_position_stop_risk()}


@app.put("/api/v1/paper-trading/positions/{symbol}/stop")
def paper_position_stop_set(symbol: str, payload: PaperPositionStopRequest) -> dict[str, Any]:
    """Persist a protective stop for an existing long paper position."""
    try:
        result = get_paper_ledger().set_position_stop(symbol, payload.stop_price)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "UPDATED", "stop": result, "risk": get_paper_ledger().open_position_stop_risk()}


@app.delete("/api/v1/paper-trading/positions/{symbol}/stop")
def paper_position_stop_clear(symbol: str) -> dict[str, Any]:
    """Clear a stop; the resulting open risk is explicitly unknown."""
    try:
        result = get_paper_ledger().set_position_stop(symbol, None)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "UPDATED", "stop": result, "risk": get_paper_ledger().open_position_stop_risk()}


@app.get("/api/v1/paper-trading/portfolio")
def paper_portfolio() -> dict[str, Any]:
    return get_paper_ledger().portfolio()


@app.get("/api/v1/paper-trading/orders")
def paper_orders(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"orders": get_paper_ledger().orders(limit)}


@app.get("/api/v1/paper-trading/summary")
def paper_statistics() -> dict[str, Any]:
    """All-history performance summary for the local paper-trading simulator."""
    return get_paper_ledger().statistics()


@app.get("/api/v1/paper-trading/journal")
def paper_journal_list(limit: int = Query(default=100, ge=1, le=200)) -> dict[str, Any]:
    return get_paper_journal().list_entries(limit)


@app.post("/api/v1/paper-trading/journal")
def paper_journal_create(payload: PaperJournalCreateRequest) -> dict[str, Any]:
    try:
        entry = get_paper_journal().create_entry(payload.model_dump())
    except PaperJournalError as exc:
        status = 409 if "already linked" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from None
    return {"status": "CREATED", "entry": entry}


@app.get("/api/v1/paper-trading/journal/export")
def paper_journal_export() -> JSONResponse:
    return JSONResponse(
        content=get_paper_journal().export_snapshot(),
        headers={"Content-Disposition": 'attachment; filename="finai-paper-journal-backup.json"'},
    )


@app.get("/api/v1/paper-trading/journal/{journal_id}")
def paper_journal_get(journal_id: int) -> dict[str, Any]:
    try:
        return {"entry": get_paper_journal().get_entry(journal_id)}
    except PaperJournalNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


@app.post("/api/v1/paper-trading/journal/{journal_id}/update")
def paper_journal_update(journal_id: int, payload: PaperJournalUpdateRequest) -> dict[str, Any]:
    try:
        entry = get_paper_journal().update_entry(journal_id, payload.model_dump(exclude_unset=True))
    except PaperJournalNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except PaperJournalError as exc:
        status = 409 if "already linked" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from None
    return {"status": "UPDATED", "entry": entry}


@app.get("/api/v1/paper-trading/attribution")
def paper_trade_attribution() -> dict[str, Any]:
    return get_paper_journal().attribution()


@app.get("/api/v1/paper-trading/control")
def paper_control_status() -> dict[str, Any]:
    return get_paper_ledger().control_status()


@app.post("/api/v1/paper-trading/control")
def paper_control_update(payload: PaperControlRequest) -> dict[str, Any]:
    if payload.enabled and not payload.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to resume simulated order entry.")
    try:
        return get_paper_ledger().set_trading_enabled(payload.enabled, reason=payload.reason)
    except LedgerError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/paper-trading/risk/drawdown-guard")
def paper_drawdown_guard_configure(payload: PaperDrawdownGuardRequest) -> dict[str, Any]:
    try:
        return get_paper_ledger().configure_drawdown_guard(payload.max_drawdown_percent)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post("/api/v1/paper-trading/risk/concentration-limits")
def paper_concentration_limits_configure(payload: PaperConcentrationLimitsRequest) -> dict[str, Any]:
    try:
        return get_paper_ledger().configure_concentration_limits(
            payload.max_sector_exposure_percent,
            payload.max_issuer_exposure_percent,
        )
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post("/api/v1/paper-trading/instruments/metadata")
def paper_instrument_metadata_set(payload: PaperInstrumentMetadataRequest) -> dict[str, Any]:
    try:
        return get_paper_ledger().set_instrument_metadata(
            payload.symbol, sector=payload.sector, issuer=payload.issuer
        )
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post("/api/v1/paper-trading/mark-to-market")
def paper_mark_to_market(payload: PaperMarkToMarketRequest) -> dict[str, Any]:
    try:
        result = get_paper_ledger().mark_to_market(payload.prices)
    except LedgerError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    # The ledger mark is already committed atomically. Evaluate matching alerts
    # per symbol as an auxiliary best-effort action; alert conflicts never undo marks.
    alert_evaluations: list[dict[str, Any]] = []
    if payload.prices:
        observed_at = result.get("risk_controls", {}).get("last_marked_at")
        try:
            from trading_intelligence.alerts import TradingAlertStore, TradingAlertError
            store = TradingAlertStore(get_paper_ledger().db_path)
            for raw_symbol, price in payload.prices.items():
                symbol = str(raw_symbol).strip().upper()
                try:
                    evaluated = store.evaluate_mark({
                        "symbol": symbol, "price": price, "observed_at": observed_at,
                        "source": "user_provided",
                    })
                    alert_evaluations.append({
                        "symbol": symbol, "status": "EVALUATED",
                        "triggered_count": evaluated["triggered_count"],
                        "triggered": evaluated["triggered"],
                    })
                except TradingAlertError as exc:
                    alert_evaluations.append({
                        "symbol": symbol, "status": "SKIPPED", "triggered_count": 0,
                        "triggered": [], "message": str(exc),
                    })
        except Exception as exc:
            alert_evaluations = [{
                "symbol": str(symbol).strip().upper(), "status": "UNAVAILABLE",
                "triggered_count": 0, "triggered": [], "reason": type(exc).__name__,
            } for symbol in payload.prices]
    return {**result, "alert_evaluations": alert_evaluations}


@app.post("/api/v1/paper-trading/risk/acknowledge")
def paper_drawdown_guard_acknowledge(payload: PaperDrawdownAcknowledgeRequest) -> dict[str, Any]:
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to acknowledge the drawdown guard.")
    try:
        return get_paper_ledger().acknowledge_drawdown_guard(confirm=True)
    except LedgerError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@app.get("/api/v1/paper-trading/export")
def paper_export() -> JSONResponse:
    snapshot = get_paper_ledger().export_snapshot()
    return JSONResponse(
        content=snapshot,
        headers={
            "Content-Disposition": 'attachment; filename="finai-paper-trading-backup.json"'
        },
    )


@app.post("/api/v1/paper-trading/import")
def paper_import(payload: PaperImportRequest) -> dict[str, Any]:
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to replace the paper-trading account.")
    if len(json.dumps(payload.snapshot, separators=(",", ":"))) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Paper-trading backups must be 10 MB or smaller.")
    try:
        return get_paper_ledger().restore_snapshot(payload.snapshot)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post("/api/v1/paper-trading/orders")
def paper_place_order(payload: PaperOrderRequest) -> dict[str, Any]:
    try:
        order = get_paper_ledger().place_order(
            symbol=payload.symbol,
            side=payload.side,
            quantity=payload.quantity,
            price=payload.price,
            fee_rate=payload.fee_rate,
            client_order_id=payload.client_order_id,
            sector=payload.sector,
            issuer=payload.issuer,
            stop_price=payload.stop_price,
            suitability=payload.suitability.model_dump() if payload.suitability is not None else None,
        )
    except IdempotencyConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PaperTradingPausedError as exc:
        raise HTTPException(status_code=423, detail=str(exc)) from exc
    except LedgerError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if order.get("idempotency_replayed"):
        alert_evaluation: dict[str, Any] = {"status": "SKIPPED_IDEMPOTENT_REPLAY", "evaluated_count": 0, "triggered_count": 0, "triggered": []}
    else:
        try:
            from trading_intelligence.alerts import TradingAlertStore, TradingAlertError
            alert_evaluation = TradingAlertStore(get_paper_ledger().db_path).evaluate_mark({
                "symbol": order["symbol"], "price": order["price"],
                "observed_at": order["created_at"], "source": "paper_fill",
            })
        except TradingAlertError as exc:
            # The ledger fill is already committed; an alert conflict must not undo it.
            alert_evaluation = {"status": "SKIPPED", "reason": "MARK_REJECTED", "message": str(exc)}
        except Exception as exc:
            # Alert storage is auxiliary and must never block a valid paper fill.
            alert_evaluation = {"status": "UNAVAILABLE", "reason": type(exc).__name__}
    return {"status": "FILLED_SIMULATED", "order": order, "portfolio": get_paper_ledger().portfolio(), "alert_evaluation": alert_evaluation}


@app.post("/api/v1/paper-trading/orders/suitability-gated")
def paper_place_suitability_gated_order(payload: PaperSuitabilityGatedOrderRequest) -> dict[str, Any]:
    """Create a paper BUY only after the suitability gate passes in the ledger transaction."""
    if payload.side != "BUY":
        raise HTTPException(status_code=422, detail="The suitability-gated order path accepts BUY orders only.")
    return paper_place_order(payload)


@app.post("/api/v1/paper-trading/risk-budget/preview")
def paper_risk_budget_preview(payload: PaperRiskBudgetPreviewRequest) -> dict[str, Any]:
    """Preview sizing using ledger-derived open stop-risk; never creates an order."""
    from trading_intelligence.risk_budget import allocate_portfolio_risk

    ledger = get_paper_ledger()
    try:
        risk_snapshot = ledger.open_position_stop_risk()
    except LedgerError as exc:
        raise HTTPException(status_code=503, detail=f"Persisted paper risk is unavailable: {exc}") from None
    if not risk_snapshot.get("complete") or risk_snapshot.get("total_stop_risk") is None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "OPEN_RISK_INCOMPLETE",
                "message": "Risk preview is blocked until every open paper position has a valid persisted protective stop and multiplier.",
                "unprotected_symbols": risk_snapshot.get("unprotected_symbols", []),
            },
        )
    ledger_open_risk = Decimal(risk_snapshot["total_stop_risk"])
    if payload.open_risk_amount is not None and Decimal(str(payload.open_risk_amount)) != ledger_open_risk:
        raise HTTPException(
            status_code=409,
            detail="Caller-supplied open_risk_amount does not match the persisted ledger; omit it and use ledger-derived risk.",
        )
    controls = ledger.control_status()
    guard = controls["drawdown_guard"]
    equity = guard.get("current_equity")
    if equity is None:
        raise HTTPException(status_code=503, detail="Paper account equity is unavailable.")

    # Apply the ledger's persisted sector ceiling to the preview. The ledger is
    # the source of existing exposure; candidate labels remain user-supplied and
    # are explicitly not authenticated instrument-master data.
    try:
        concentration = ledger.concentration_status()
    except LedgerError as exc:
        raise HTTPException(status_code=503, detail=f"Persisted concentration controls are unavailable: {exc}") from None
    candidates = [item.model_dump(exclude_none=True) for item in payload.candidates]

    # A preview is one allocation batch. Duplicate instruments would otherwise
    # be treated as independent candidates and could each consume a per-position
    # ceiling before the resulting orders are placed. Reject ambiguity here;
    # this is still a preview, not a reservation or order transaction.
    normalized_symbols = [str(item["symbol"]).strip().upper() for item in candidates]
    duplicate_symbols = sorted({
        symbol for symbol in normalized_symbols
        if normalized_symbols.count(symbol) > 1
    })
    if duplicate_symbols:
        raise HTTPException(status_code=409, detail={
            "code": "DUPLICATE_CANDIDATE_SYMBOL",
            "message": "Submit at most one candidate per instrument in a risk preview so position-level limits cannot be counted more than once.",
            "symbols": duplicate_symbols,
        })

    # Apply the persisted issuer ceiling in the same preview pass as sector
    # sizing. The generic allocator accepts a candidate-level notional cap;
    # derive that cap from ledger equity less the existing issuer exposure.
    # To avoid order-dependent over-allocation inside one issuer, this version
    # deliberately rejects duplicate issuer candidates in a single batch.
    if concentration.get("issuer_limit_enabled"):
        issuer_breaches = [
            item for item in concentration.get("existing_breaches", [])
            if item.get("dimension") == "ISSUER"
        ]
        if issuer_breaches:
            raise HTTPException(status_code=409, detail={
                "code": "EXISTING_ISSUER_EXPOSURE_BREACH",
                "message": "Risk preview is blocked while persisted paper holdings exceed the configured issuer ceiling.",
                "breaches": issuer_breaches,
            })
        missing_issuers = [item["symbol"] for item in candidates if not item.get("issuer")]
        if missing_issuers:
            raise HTTPException(status_code=409, detail={
                "code": "CANDIDATE_ISSUER_REQUIRED",
                "message": "Every candidate needs an issuer classification while the persisted issuer exposure ceiling is enabled.",
                "symbols": missing_issuers,
            })
        issuer_keys = [str(item["issuer"]).strip().upper() for item in candidates]
        duplicate_issuers = sorted({key for key in issuer_keys if issuer_keys.count(key) > 1})
        if duplicate_issuers:
            raise HTTPException(status_code=409, detail={
                "code": "DUPLICATE_CANDIDATE_ISSUER",
                "message": "Submit at most one candidate per issuer in a risk preview; split batches only after reviewing the first preview.",
                "issuers": duplicate_issuers,
            })
        equity_amount = Decimal(str(equity))
        issuer_exposure = concentration.get("current_issuer_exposure_percent", {})
        issuer_cap = Decimal(str(concentration["max_issuer_exposure_percent"]))
        for item in candidates:
            key = str(item["issuer"]).strip().upper()
            existing_percent = Decimal(str(issuer_exposure.get(key, "0")))
            remaining_amount = max(
                Decimal("0"),
                equity_amount * issuer_cap / Decimal("100")
                - equity_amount * existing_percent / Decimal("100"),
            )
            issuer_position_cap = float(remaining_amount / equity_amount * Decimal("100"))
            if issuer_position_cap <= 0:
                issuer_position_cap = 1e-9  # positive schema/domain cap; quantity rounds down to zero
            requested_cap = item.get("max_position_percent", payload.max_position_percent)
            item["max_position_percent"] = min(float(requested_cap), issuer_position_cap)

    if concentration.get("sector_limit_enabled"):
        if concentration.get("existing_breaches"):
            sector_breaches = [item for item in concentration["existing_breaches"] if item.get("dimension") == "SECTOR"]
            if sector_breaches:
                raise HTTPException(status_code=409, detail={
                    "code": "EXISTING_SECTOR_EXPOSURE_BREACH",
                    "message": "Risk preview is blocked while persisted paper holdings exceed the configured sector ceiling.",
                    "breaches": sector_breaches,
                })
        missing = [item["symbol"] for item in candidates if not item.get("sector")]
        if missing:
            raise HTTPException(status_code=409, detail={
                "code": "CANDIDATE_SECTOR_REQUIRED",
                "message": "Every candidate needs a sector classification while the persisted sector exposure ceiling is enabled.",
                "symbols": missing,
            })
        equity_amount = Decimal(str(equity))
        existing_sector_amounts = {
            str(key).strip().upper(): float(equity_amount * Decimal(str(percent)) / Decimal("100"))
            for key, percent in concentration.get("current_sector_exposure_percent", {}).items()
        }
        for item in candidates:
            existing_sector_amounts.setdefault(str(item["sector"]).strip().upper(), 0.0)
        # Candidate labels are normalized consistently with persisted groups.
        for item in candidates:
            item["exposure_group"] = str(item["sector"]).strip().upper()
        try:
            result = allocate_portfolio_risk({
                "account_equity": equity,
                "portfolio_risk_percent": payload.portfolio_risk_percent,
                "open_risk_amount": float(ledger_open_risk),
                "max_position_percent": payload.max_position_percent,
                "require_freshness_metadata": payload.require_freshness_metadata,
                "max_group_exposure_percent": concentration["max_sector_exposure_percent"],
                "existing_group_exposure_amounts": existing_sector_amounts,
                "current_drawdown_percent": guard.get("current_drawdown_percent", 0),
                "max_drawdown_percent": guard.get("max_drawdown_percent", 0),
                "kill_switch_active": not controls.get("enabled", False) or guard.get("status") == "TRIGGERED",
                "candidates": candidates,
            })
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
    else:
        try:
            result = allocate_portfolio_risk({
                "account_equity": equity,
                "portfolio_risk_percent": payload.portfolio_risk_percent,
                "open_risk_amount": float(ledger_open_risk),
                "max_position_percent": payload.max_position_percent,
                "require_freshness_metadata": payload.require_freshness_metadata,
                "current_drawdown_percent": guard.get("current_drawdown_percent", 0),
                "max_drawdown_percent": guard.get("max_drawdown_percent", 0),
                "kill_switch_active": not controls.get("enabled", False) or guard.get("status") == "TRIGGERED",
                "candidates": candidates,
            })
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
    result["paper_account_status"] = controls["status"]
    result["drawdown_guard"] = guard
    result["ledger_open_risk"] = risk_snapshot
    result["persisted_sector_controls"] = concentration
    result["persisted_issuer_controls"] = {
        "enabled": concentration.get("issuer_limit_enabled", False),
        "max_issuer_exposure_percent": concentration.get("max_issuer_exposure_percent"),
        "current_issuer_exposure_percent": concentration.get("current_issuer_exposure_percent", {}),
        "classification_source": concentration.get("classification_source"),
        "valuation_note": concentration.get("valuation_note"),
    }
    result["open_risk_source"] = "PERSISTED_PAPER_LEDGER"
    result["preview_only"] = True
    result["orders_created"] = 0
    result["assumptions"].append(
        "Current equity and drawdown come from the local paper ledger's last simulated fill or user-supplied mark; refresh marks before interpreting this preview."
    )
    return result


@app.post("/api/v1/paper-trading/reset")
def paper_reset(payload: PaperResetRequest) -> dict[str, Any]:
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to reset the simulation.")
    return get_paper_ledger().reset()


@app.get("/api/v1/resources")
def resources() -> dict[str, Any]:
    return {"count": len(RESOURCE_CATALOG), "items": RESOURCE_CATALOG}


@app.get("/api/v1/compliance/catalog")
def compliance_catalog() -> dict[str, Any]:
    return {"count": len(COMPLIANCE_CATALOG), "items": COMPLIANCE_CATALOG, "notice": "Links point to official public sources. FinAI does not provide legal or tax advice."}


@app.get("/api/v1/knowledge/investment-routes")
def investment_routes() -> dict[str, Any]:
    return {"count": len(INVESTMENT_ROUTES), "items": INVESTMENT_ROUTES}


@app.post("/api/v1/research/concepts")
def concept_research(payload: ConceptAnalysisRequest) -> dict[str, Any]:
    if os.environ.get("FINAI_ENABLE_CONCEPT_BOTTLENECK", "").strip().lower() not in {"1", "true", "yes"}:
        raise HTTPException(
            status_code=404,
            detail={"code": "FEATURE_DISABLED", "feature": "concept_bottleneck"},
        )
    from research.concepts.model import analyze, ConceptAnalysisError
    try:
        analysis = analyze(payload.text, mode=payload.mode, top_k=payload.top_k)
    except ConceptAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {
        "status": "ANALYZED",
        "analysis": analysis,
        "disclaimer": "Research-only lexical concept signals. Scores are not probabilities; rule signals are not personalized financial advice.",
    }


def _knowledge_evidence_provenance(doc: Any, retrieved_at: datetime) -> dict[str, Any] | None:
    """Create a non-persistent content identity for safe HTTPS-backed RAG results."""
    source_uri = getattr(doc, "url", None)
    content = getattr(doc, "text", None)
    source_title = getattr(doc, "title", None) or getattr(doc, "source", None) or "Retrieved excerpt"
    from research.knowledge_substrate.provenance import create_evidence_identity

    return create_evidence_identity(
        content=content,
        source_uri=source_uri,
        source_title=source_title,
        retrieved_at=retrieved_at,
        now=retrieved_at,
    )


@app.post("/api/v1/knowledge/search")
def knowledge_search(payload: KnowledgeSearchRequest) -> dict[str, Any]:
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Query must contain searchable text.")

    try:
        documents = _get_knowledge_retriever().retrieve(query, top_k=payload.top_k)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "RAG_UNAVAILABLE",
                "message": (
                    "Install the optional retrieval dependencies and build the local "
                    "corpus before searching."
                ),
                "cause": type(exc).__name__,
            },
        ) from None

    method = documents[0].retrieval_method if documents else "no_results"
    warning = documents[0].retrieval_warning if documents else None
    provenance_timestamp = datetime.now(timezone.utc)
    from rag.temporal_metadata import assess_document_temporal
    return {
        "status": "RETRIEVED" if documents else "NO_EVIDENCE",
        "query": query,
        "retrieval_method": method,
        "retrieval_warning": warning,
        "evidence_count": len(documents),
        "documents": [
            {
                "document_id": doc.document_id,
                "title": doc.title,
                "source": doc.source,
                "date": doc.date,
                "url": getattr(doc, "url", None),
                "text": doc.text,
                "lexical_score": doc.lexical_score,
                "semantic_score": doc.semantic_score,
                "fused_score": doc.fused_score,
                "retrieval_method": doc.retrieval_method,
                "retrieval_warning": doc.retrieval_warning,
                "temporal": getattr(doc, "temporal", None) or assess_document_temporal(getattr(doc, "date", None), as_of=provenance_timestamp),
                "provenance": _knowledge_evidence_provenance(doc, provenance_timestamp),
            }
            for doc in documents
        ],
        "disclaimer": (
            "Local educational excerpts only. The seed corpus is small and may be "
            "incomplete or outdated; verify source material and current rules."
        ),
    }


@app.get("/api/v1/market/analyst")
def market_analyst(symbol: str = Query(default="NIFTY", max_length=24)) -> dict[str, Any]:
    return {"status": "PROVIDER_UNCONFIGURED", "symbol": symbol.upper(), "data": None, "message": "No live market-data provider is configured. FinAI intentionally does not invent prices or signals."}


@app.get("/api/v1/market/analyst/explain")
def market_explain(symbol: str = Query(default="NIFTY", max_length=24)) -> dict[str, Any]:
    return {"status": "PROVIDER_UNCONFIGURED", "symbol": symbol.upper(), "explanation": None, "message": "Live price, indicators and market context are unavailable without a data provider. No investment recommendation is generated."}


@app.get("/api/v1/crypto/ohlcv")
def crypto_ohlcv(symbol: str = Query(default="BTCUSDT", max_length=24), interval: str = Query(default="1d", max_length=12)) -> dict[str, Any]:
    return {"status": "PROVIDER_UNCONFIGURED", "symbol": symbol.upper(), "interval": interval, "candles": [], "message": "Crypto OHLCV feed is not configured; no sample candles are presented as live data."}


@app.get("/api/v1/crypto/arbitrage/scan-all")
def crypto_arbitrage() -> dict[str, Any]:
    return {"status": "PROVIDER_UNCONFIGURED", "opportunities": [], "message": "Exchange connections, fees and executable quotes are required before arbitrage analysis can be performed."}


@app.get("/api/v1/crypto/mining/btc")
def bitcoin_mining() -> dict[str, Any]:
    return {"status": "PROVIDER_UNCONFIGURED", "data": None, "message": "Current difficulty, hashrate, network fees and electricity prices are not connected. No profitability estimate is shown."}


@app.get("/api/v1/system/capabilities")
def capabilities() -> dict[str, Any]:
    research_features = []
    if os.environ.get("FINAI_ENABLE_CONCEPT_BOTTLENECK", "").strip().lower() in {"1", "true", "yes"}:
        research_features.append("concept_bottleneck")
    if os.environ.get("FINAI_ENABLE_DAG_STRESS_PROPAGATION", "").strip().lower() in {"1", "true", "yes"}:
        research_features.append("dag_stress_propagation")
    if os.environ.get("FINAI_ENABLE_REVERSE_STRESS", "").strip().lower() in {"1", "true", "yes"}:
        research_features.append("reverse_stress")
    if os.environ.get("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", "").strip().lower() in {"1", "true", "yes"}:
        research_features.append("cyclic_stress_propagation")
    if os.environ.get("FINAI_ENABLE_PROVENANCE_RESEARCH", "").strip().lower() in {"1", "true", "yes"}:
        research_features.append("provenance_ranking")
        research_features.append("provenance_store")
        research_features.append("claim_check")
        research_features.append("provenance_temporal_check")
    return {
        "offline": True,
        "api_keys_required_for_core": False,
        "live_market_data": False,
        "banking_connectors": False,
        "features": ["chat_offline", "emi_calculator", "sip_projection", "compound_interest", "portfolio_analysis", "paper_trading_simulation", "finance_study_hub", "budget_planner", "trading_intelligence"],
        "research_features": research_features,
        "paper_trading_limits": {
            "max_order_notional": format_limit(resolve_max_order_notional(os.environ.get("FINAI_PAPER_MAX_ORDER_NOTIONAL"))),
            "currency": "INR",
            "enforced": resolve_max_order_notional(os.environ.get("FINAI_PAPER_MAX_ORDER_NOTIONAL")) is not None,
            "default_max_order_notional": str(DEFAULT_MAX_ORDER_NOTIONAL),
            "max_position_notional": format_limit(resolve_max_position_notional(os.environ.get("FINAI_PAPER_MAX_POSITION_NOTIONAL"))),
            "position_limit_enforced": resolve_max_position_notional(os.environ.get("FINAI_PAPER_MAX_POSITION_NOTIONAL")) is not None,
            "default_max_position_notional": str(DEFAULT_MAX_POSITION_NOTIONAL),
            "scope": "per-order and per-symbol gross notional; position cap is checked on BUY at the entered fill price",
        },
    }
