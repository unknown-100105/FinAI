import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from app.constants import APP_VERSION
from llm.local_openai_compatible import local_model_status as get_local_model_status

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/status")
def status() -> dict[str, Any]:
    local_model = get_local_model_status()
    return {
        "status": "ok",
        "app_version": APP_VERSION,
        "api_prefixes": [
            "/api/v1/chat",
            "/api/v1/finance",
            "/api/v1/portfolio",
            "/api/v1/paper-trading",
            "/api/v1/paper-trading/control",
            "/api/v1/market",
            "/api/v1/market/analyst",
            "/api/v1/crypto",
            "/api/v1/investments",
            "/api/v1/compliance",
            "/api/v1/knowledge",
            "/api/v1/resources",
            "/api/v1/models",
            "/api/v1/trading-intelligence",
        ],
        "capabilities": {
            "finance_calculators": "DETERMINISTIC",
            "chat": local_model["status"] if local_model["configured"] else "DETERMINISTIC_AND_RETRIEVAL_ONLY",
            "market_data": "NOT_CONFIGURED",
            "trading_analysis": "USER_SUPPLIED_OR_SYNTHETIC_CANDLES_ONLY",
            "broker_execution": "DISABLED",
            "paper_trading": "LOCAL_SIMULATION_ONLY",
        },
    }


@router.get("/local-model-status")
def local_model_readiness(probe: bool = Query(default=False)) -> dict[str, Any]:
    """Report local model configuration; probing is opt-in and loopback-only."""
    return get_local_model_status(probe=probe)


@router.get("/readiness")
def readiness() -> dict[str, Any]:
    """Expose capability boundaries instead of equating API health with product readiness."""
    database_path = Path(os.environ.get("FINAI_RAG_DB_PATH", "data/rag/finai_rag.db"))
    local_model = get_local_model_status()
    market_data_path = Path(os.environ.get("FINAI_MARKET_DATA_DB", "data/market_data.sqlite3"))
    portfolio_workspace_path = Path(os.environ.get("FINAI_PORTFOLIO_DB", "data/portfolio_workspace.sqlite3"))
    return {
        "status": "CORE_API_READY",
        "app_version": APP_VERSION,
        "capabilities": {
            "finance_calculators": {"status": "READY", "mode": "deterministic"},
            "chat": {
                "status": local_model["status"] if local_model["configured"] else "DETERMINISTIC_AND_RETRIEVAL_ONLY",
                "local_model": local_model["status"],
            },
            "knowledge_retrieval": {
                "status": "DATABASE_PRESENT" if database_path.is_file() else "DATABASE_MISSING",
                "mode": "FTS5 lexical fallback; semantic retrieval is optional",
            },
            "historical_market_data": {
                "status": "DATABASE_PRESENT" if market_data_path.is_file() else "IMPORT_READY_EMPTY",
                "mode": "Local SQLite storage for user-provided historical OHLCV",
                "live_data": False,
            },
            "portfolio_workspace": {
                "status": "DATABASE_PRESENT" if portfolio_workspace_path.is_file() else "IMPORT_READY_EMPTY",
                "mode": "Persistent local holdings; user-maintained quantities and marks",
                "live_prices": False,
                "broker_connected": False,
            },
            "market_data": {"status": "NOT_CONFIGURED", "live_data": False},
            "trading_analysis": {"status": "USER_DATA_REQUIRED", "synthetic_demo_available": True},
            "paper_trading": {"status": "SIMULATION_ONLY", "broker_connected": False},
            "broker_execution": {"status": "DISABLED"},
            "hosted_model_inference": {"status": "DISABLED"},
        },
        "note": "CORE_API_READY means the HTTP API is serving. It does not certify market feeds, local model inference, research validity or production readiness.",
    }
