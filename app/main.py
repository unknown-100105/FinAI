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
from pydantic import BaseModel, Field, FiniteFloat
from paper_trading.ledger import PaperTradingLedger, LedgerError

from finance_engine.engine import FinanceEngine
from finance_engine.budget import BudgetAnalyzer
from portfolio.engine import PortfolioEngine

from app.constants import APP_VERSION, DISCLAIMER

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
app.add_middleware(
    LocalRateLimitMiddleware,
    limit=configured_requests_per_minute(),
)
app.add_middleware(ImportBodyLimitMiddleware, limit=10 * 1024 * 1024)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(origins + extra_origins)),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    allow_credentials=False,
)

from app.models_api import router as models_router