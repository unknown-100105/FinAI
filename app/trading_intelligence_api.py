"""Keyless Trading Intelligence endpoints for caller-supplied candles."""
from __future__ import annotations
import os
import re
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field,FiniteFloat,StrictBool,field_validator,model_validator
from trading_intelligence.engine import STRATEGIES,analyze_market
from trading_intelligence.attribution import summarize_trade_attribution
from trading_intelligence.backtest import run_backtest
from trading_intelligence.walk_forward import run_walk_forward
from trading_intelligence.sensitivity import run_execution_sensitivity
from trading_intelligence.portfolio_backtest import run_portfolio_backtest
from trading_intelligence.shared_cash_portfolio import run_shared_cash_portfolio_backtest
from trading_intelligence.options import OPTIONS_STRATEGY_CATALOG, analyze_options_strategy
from trading_intelligence.catalog import build_catalog
from trading_intelligence.scanner import scan_markets
from trading_intelligence.pairs import analyze_pairs
from trading_intelligence.pairs_discovery import discover_pairs
from trading_intelligence.pairs_backtest import run_pairs_backtest
from trading_intelligence.alerts import TradingAlertStore, TradingAlertError, TradingAlertNotFoundError, TradingAlertConflictError
from trading_intelligence.risk_budget import allocate_portfolio_risk, normalize_exposure_group
from trading_intelligence.correlation_guard import screen_correlated_exposure
from trading_intelligence.correlation_risk import assess_portfolio_volatility
from paper_trading.stop_risk import StopRiskError, summarize_open_stop_risk
from trading_intelligence.order_book import evaluate_two_venue_depth
from trading_intelligence.suitability_gate import SuitabilityInput, evaluate_suitability
from trading_intelligence.ipo_analysis import analyze_ipo_diligence
from trading_intelligence.calibration import evaluate_probability_calibration
from trading_intelligence.market_data_store import HistoricalOhlcvStore, MarketDataStoreError
from trading_intelligence.market_data_quality import assess_dataset_quality
from datetime import datetime, timezone
import unicodedata
router=APIRouter(prefix="/api/v1/trading-intelligence",tags=["trading-intelligence"])

class FinAIRequestModel(BaseModel):
 @field_validator("*", mode="before")
 @classmethod
 def reject_boolean_financial_numbers(cls, value, info):
  field = cls.model_fields.get(info.field_name)
  annotation = str(field.annotation).lower() if field is not None else ""
  if isinstance(value, bool) and "float" in annotation:
   raise ValueError("Boolean values are not valid financial numeric inputs.")
  return value

class Candle(FinAIRequestModel):
 model_config={"extra":"forbid"}
 open:FiniteFloat=Field(gt=0,le=1e12)
 high:FiniteFloat=Field(gt=0,le=1e12)
 low:FiniteFloat=Field(gt=0,le=1e12)
 close:FiniteFloat=Field(gt=0,le=1e12)
 volume:FiniteFloat=Field(ge=0,le=1e18)
 timestamp:str|None=Field(default=None,max_length=64)

 @field_validator("open","high","low","close","volume",mode="before")
 @classmethod
 def reject_boolean_ohlcv_values(cls,value):
  if isinstance(value,bool):
   raise ValueError("OHLCV numeric fields must be numbers, not booleans.")
  return value

 @model_validator(mode="after")
 def validate_ohlc_range(self):
  if self.high < max(self.open, self.close, self.low):
   raise ValueError("OHLC range: high must be at least open, close, and low")
  if self.low > min(self.open, self.close, self.high):
   raise ValueError("OHLC range: low must be at most open, close, and high")
  return self

class MarketDataImportRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"]
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]
 source_name:str=Field(min_length=1,max_length=120)
 bars:list[Candle]=Field(min_length=2,max_length=2000)

 @field_validator("symbol")
 @classmethod
 def normalize_market_data_symbol(cls,value):
  normalized=value.strip().upper()
  if not re.fullmatch(r"[A-Z0-9][A-Z0-9._:/-]{0,23}",normalized):
   raise ValueError("Symbol must contain 1–24 supported ticker characters.")
  return normalized

 @field_validator("source_name")
 @classmethod
 def validate_market_data_source_name(cls,value):
  normalized=value.strip()
  if not normalized or any(ord(char)<32 for char in normalized):
   raise ValueError("Source name must be non-empty and contain no control characters.")
  return normalized


class AnalysisRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"]="EQUITY"
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]="1d"
 source:Literal["user_provided","synthetic_demo"]="user_provided"
 account_equity:FiniteFloat=Field(gt=0,le=1e12)
 risk_percent:FiniteFloat=Field(gt=0,le=2)
 max_position_percent:FiniteFloat=Field(gt=0,le=100)
 transaction_cost_bps:FiniteFloat=Field(ge=0,le=5000)
 slippage_bps:FiniteFloat=Field(ge=0,le=5000)
 bars:list[Candle]=Field(min_length=1,max_length=500)

class ScannerInstrument(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"]="EQUITY"
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]="1d"
 bars:list[Candle]=Field(min_length=50,max_length=500)
 confirmation_timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]|None=None
 confirmation_bars:list[Candle]|None=Field(default=None,min_length=50,max_length=500)
 sector:str|None=Field(default=None,max_length=64,strict=True)
 issuer:str|None=Field(default=None,max_length=64,strict=True)

class ScannerExposure(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 market_value:FiniteFloat=Field(ge=0,le=1e12)
 sector:str|None=Field(default=None,max_length=64,strict=True)
 issuer:str|None=Field(default=None,max_length=64,strict=True)

class ScannerRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 source:Literal["user_provided","synthetic_demo"]="user_provided"
 account_equity:FiniteFloat=Field(gt=0,le=1e12)
 risk_percent:FiniteFloat=Field(gt=0,le=2)
 max_position_percent:FiniteFloat=Field(gt=0,le=100)
 transaction_cost_bps:FiniteFloat=Field(ge=0,le=5000)
 slippage_bps:FiniteFloat=Field(ge=0,le=5000)
 max_active_positions:int=Field(default=3,ge=1,le=10,strict=True)
 max_pairwise_correlation:FiniteFloat=Field(default=0.90,ge=0.5,le=1)
 max_sector_exposure_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 max_issuer_exposure_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 current_drawdown_percent:FiniteFloat|None=Field(default=None,ge=0,le=100)
 max_drawdown_percent:FiniteFloat=Field(default=0,ge=0,le=100)
 kill_switch_active:StrictBool=False
 existing_exposures:list[ScannerExposure]|None=Field(default=None,max_length=100)
 instruments:list[ScannerInstrument]=Field(min_length=2,max_length=10)

class PairsLegRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 bars:list[Candle]=Field(min_length=60,max_length=500)

class PairsAnalysisRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 leg_a:PairsLegRequest
 leg_b:PairsLegRequest
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO"]="EQUITY"
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]="1d"
 source:Literal["user_provided","synthetic_demo"]="user_provided"
 calibration_bars:int=Field(default=80,ge=40,le=400,strict=True)
 entry_z:FiniteFloat=Field(default=2.0,ge=1.5,le=4.0)
 exit_z:FiniteFloat=Field(default=0.5,ge=0,le=1.5)
 transaction_cost_bps:FiniteFloat=Field(default=5.0,ge=0,le=5000)
 slippage_bps:FiniteFloat=Field(default=5.0,ge=0,le=5000)

class PairsDiscoveryRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 pairs:list[PairsAnalysisRequest]=Field(min_length=2,max_length=25)
 false_discovery_rate:FiniteFloat=Field(default=0.05,gt=0,le=0.20)

class PairsBacktestRequest(PairsAnalysisRequest):
 short_borrow_available:bool=False
 annual_borrow_rate_bps:FiniteFloat=Field(default=0,ge=0,le=50000)
 stop_z:FiniteFloat=Field(default=4.0,gt=1.5,le=8)
 max_holding_bars:int=Field(default=60,ge=1,le=252,strict=True)
 initial_equity:FiniteFloat=Field(default=100000,gt=0,le=1e12)

class BacktestRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO"]="EQUITY"
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]="1d"
 source:Literal["user_provided","synthetic_demo"]="user_provided"
 strategy:Literal["trend_following","momentum","mean_reversion","breakout"]
 initial_capital:FiniteFloat=Field(gt=0,le=1e12)
 risk_percent:FiniteFloat=Field(gt=0,le=2)
 max_position_percent:FiniteFloat=Field(gt=0,le=100)
 transaction_cost_bps:FiniteFloat=Field(ge=0,le=5000)
 slippage_bps:FiniteFloat=Field(ge=0,le=5000)
 max_volume_participation_percent:FiniteFloat=Field(default=10,gt=0,le=100)
 bars:list[Candle]=Field(min_length=50,max_length=2000)

class WalkForwardRequest(BacktestRequest):
 folds:int=Field(default=3,ge=2,le=5)
 warmup_bars:int=Field(default=50,ge=50,le=500)

class OptionsLegRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 instrument_type:Literal["OPTION","UNDERLYING"]="OPTION"
 side:Literal["LONG","SHORT"]
 quantity:FiniteFloat=Field(gt=0,le=1_000_000)
 multiplier:FiniteFloat=Field(default=1,gt=0,le=1_000_000)
 option_type:Literal["CALL","PUT"]|None=None
 strike:FiniteFloat|None=Field(default=None,gt=0,le=1e12)
 implied_volatility_percent:FiniteFloat|None=Field(default=None,gt=0,le=500)
 market_premium:FiniteFloat|None=Field(default=None,ge=0,le=1e12)
 days_to_expiry:FiniteFloat|None=Field(default=None,ge=0,le=3650)

class OptionsAnalysisRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 spot:FiniteFloat=Field(gt=0,le=1e12)
 days_to_expiry:FiniteFloat=Field(ge=0,le=3650)
 risk_free_rate_percent:FiniteFloat=Field(default=0,ge=-20,le=50)
 dividend_yield_percent:FiniteFloat=Field(default=0,ge=-20,le=50)
 display_range_percent:FiniteFloat=Field(default=50,ge=10,le=200)
 curve_points:int=Field(default=61,ge=21,le=201,strict=True)
 fee_per_unit:FiniteFloat=Field(default=0,ge=0,le=1_000_000)
 legs:list[OptionsLegRequest]=Field(min_length=1,max_length=8)

class SensitivityScenario(FinAIRequestModel):
 model_config={"extra":"forbid"}
 name:str=Field(min_length=1,max_length=40)
 risk_percent:FiniteFloat|None=Field(default=None,gt=0,le=2)
 max_position_percent:FiniteFloat|None=Field(default=None,gt=0,le=100)
 transaction_cost_bps:FiniteFloat|None=Field(default=None,ge=0,le=5000)
 slippage_bps:FiniteFloat|None=Field(default=None,ge=0,le=5000)

class ExecutionSensitivityRequest(BacktestRequest):
 scenarios:list[SensitivityScenario]=Field(min_length=1,max_length=6)

class PortfolioBacktestInstrument(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO"]="EQUITY"
 sector:str|None=Field(default=None,max_length=64,strict=True)
 issuer:str|None=Field(default=None,max_length=64,strict=True)
 bars:list[Candle]=Field(min_length=50,max_length=2000)

class PortfolioBacktestRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 timeframe:Literal["1m","5m","15m","1h","4h","1d","1w","1mo"]="1d"
 source:Literal["user_provided","synthetic_demo"]="user_provided"
 strategy:Literal["trend_following","momentum","mean_reversion","breakout"]
 initial_capital:FiniteFloat=Field(gt=0,le=1e12)
 risk_percent:FiniteFloat=Field(gt=0,le=2)
 max_position_percent:FiniteFloat=Field(gt=0,le=100)
 transaction_cost_bps:FiniteFloat=Field(ge=0,le=5000)
 slippage_bps:FiniteFloat=Field(ge=0,le=5000)
 instruments:list[PortfolioBacktestInstrument]=Field(min_length=2,max_length=8)

class SharedCashPortfolioBacktestRequest(PortfolioBacktestRequest):
 max_portfolio_exposure_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 max_drawdown_percent:FiniteFloat=Field(default=0,ge=0,le=100)
 max_sector_exposure_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 max_issuer_exposure_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 correlation_penalty:FiniteFloat=Field(default=0.5,ge=0,le=1)
 correlation_lookback_bars:int=Field(default=60,ge=20,le=252,strict=True)


class RiskBudgetCandidate(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 side:Literal["LONG","SHORT"]="LONG"
 entry_price:FiniteFloat=Field(gt=0,le=1e12)
 stop_price:FiniteFloat=Field(gt=0,le=1e12)
 multiplier:FiniteFloat=Field(default=1,gt=0,le=1_000_000)
 quantity_step:FiniteFloat=Field(default=1,gt=0,le=1_000_000)
 tick_size:FiniteFloat|None=Field(default=None,gt=0,le=1_000_000)
 max_position_percent:FiniteFloat|None=Field(default=None,gt=0,le=100)
 max_risk_percent:FiniteFloat|None=Field(default=None,gt=0,le=10)
 initial_margin_per_unit:FiniteFloat|None=Field(default=None,gt=0,le=1e12)
 margin_required:bool=Field(default=False,strict=True)
 expected_edge_bps:FiniteFloat=Field(ge=-10000,le=100000)
 estimated_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 stop_execution_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 confidence:FiniteFloat=Field(default=0,ge=0,le=1)
 data_status:Literal["VALID","STALE","MISSING","UNAVAILABLE"]="VALID"
 observed_at:str=Field(min_length=19,max_length=64)
 max_data_age_seconds:FiniteFloat=Field(default=300,gt=0,le=86400)
 observed_spread_bps:FiniteFloat|None=Field(default=None,ge=0,le=100000)
 max_spread_bps:FiniteFloat|None=Field(default=None,gt=0,le=100000)
 exposure_group:str|None=Field(default=None,min_length=1,max_length=64,strict=True)

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_risk_inputs(cls, values):
  # Pydantic's normal float coercion accepts True as 1.0. In a risk
  # request that can silently turn a boolean into a price, multiplier,
  # confidence, edge or age limit. Reject it before coercion.
  numeric_fields = (
   "entry_price", "stop_price", "multiplier", "quantity_step", "tick_size",
   "max_position_percent", "max_risk_percent", "initial_margin_per_unit",
   "expected_edge_bps", "estimated_cost_bps", "stop_execution_cost_bps",
   "confidence", "max_data_age_seconds", "observed_spread_bps", "max_spread_bps",
  )
  if isinstance(values, dict):
   for field in numeric_fields:
    if isinstance(values.get(field), bool):
     raise ValueError(f"{field} must be numeric, not boolean")
  return values

class PortfolioVolatilityPosition(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 weight:FiniteFloat=Field(ge=-10,le=10)
 annualized_volatility:FiniteFloat=Field(ge=0,le=10)

class PortfolioCorrelationRiskRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 positions:list[PortfolioVolatilityPosition]=Field(min_length=1,max_length=200)
 correlations:dict[str,dict[str,FiniteFloat]]
 max_annualized_volatility:FiniteFloat=Field(gt=0,le=10)
 candidate:PortfolioVolatilityPosition|None=None
 observed_at:str|None=Field(default=None,min_length=19,max_length=64)
 max_data_age_seconds:FiniteFloat=Field(default=300,gt=0,le=86400)

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_estimates(cls, values):
  if isinstance(values,dict):
   rows=list(values.get("positions") or [])
   if values.get("candidate") is not None: rows.append(values["candidate"])
   for row in rows:
    if isinstance(row,dict) and any(isinstance(row.get(key),bool) for key in ("weight","annualized_volatility")):
     raise ValueError("position weights and volatilities must be numeric, not boolean")
   matrix=values.get("correlations")
   if isinstance(matrix,dict):
    for row in matrix.values():
     if isinstance(row,dict) and any(isinstance(value,bool) for value in row.values()):
      raise ValueError("correlations must be numeric, not boolean")
   if isinstance(values.get("max_annualized_volatility"),bool):
    raise ValueError("max_annualized_volatility must be numeric, not boolean")
   if isinstance(values.get("max_data_age_seconds",300),bool):
    raise ValueError("max_data_age_seconds must be numeric, not boolean")
  return values

class CorrelationGuardRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbols:list[str]=Field(min_length=2,max_length=100)
 correlations:list[list[FiniteFloat]]=Field(min_length=2,max_length=100)
 max_absolute_correlation:FiniteFloat=Field(default=0.90,ge=0,le=1)
 # Correlation estimates are not actionable without an observation timestamp.
 # Missing/stale timestamps produce NO_TRADE rather than assuming freshness.
 observed_at:str|None=Field(default=None,min_length=19,max_length=64)
 max_data_age_seconds:FiniteFloat=Field(default=300,gt=0,le=86400)

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_numeric_inputs(cls, values):
  # Pydantic normally coerces bool to float (True -> 1.0). For risk
  # screening this is ambiguous input and must fail before coercion.
  if isinstance(values, dict):
   limit = values.get("max_absolute_correlation", 0.90)
   max_age = values.get("max_data_age_seconds", 300)
   if isinstance(limit, bool):
    raise ValueError("max_absolute_correlation must be numeric, not boolean")
   if isinstance(max_age, bool):
    raise ValueError("max_data_age_seconds must be numeric, not boolean")
   matrix = values.get("correlations")
   if isinstance(matrix, list):
    if any(isinstance(value, bool) for row in matrix if isinstance(row, list) for value in row):
     raise ValueError("correlations must be numeric, not boolean")
  return values

 @model_validator(mode="after")
 def validate_matrix_dimensions(self):
  if len(self.correlations)!=len(self.symbols) or any(len(row)!=len(self.symbols) for row in self.correlations):
   raise ValueError("correlation matrix dimensions must match symbols")
  return self

class PaperOpenPosition(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 quantity:FiniteFloat=Field(ge=0,le=1e12)
 average_cost:FiniteFloat=Field(gt=0,le=1e12)
 stop_price:FiniteFloat|None=Field(default=None,gt=0,le=1e12)
 multiplier:FiniteFloat|None=Field(default=None,gt=0,le=1_000_000)
 exposure_group:str|None=Field(default=None,min_length=1,max_length=64,strict=True)

class PortfolioRiskBudgetRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 account_equity:FiniteFloat=Field(gt=0,le=1e12)
 portfolio_risk_percent:FiniteFloat=Field(gt=0,le=10)
 open_risk_amount:FiniteFloat|None=Field(default=None,ge=0,le=1e12)
 open_positions:list[PaperOpenPosition]|None=Field(default=None,max_length=100)
 max_position_percent:FiniteFloat=Field(default=20,gt=0,le=100)
 max_new_notional_percent:FiniteFloat=Field(default=100,gt=0,le=100)
 available_margin_amount:FiniteFloat|None=Field(default=None,ge=0,le=1e12)
 require_margin_metadata:bool=Field(default=False,strict=True)
 require_freshness_metadata:bool=Field(default=False,strict=True)
 max_total_exposure_percent:FiniteFloat|None=Field(default=None,gt=0,le=1000)
 existing_exposure_amount:FiniteFloat|None=Field(default=None,ge=0,le=1e12)
 max_group_exposure_percent:FiniteFloat|None=Field(default=None,gt=0,le=1000)
 existing_group_exposure_amounts:dict[str,FiniteFloat]|None=Field(default=None)
 current_drawdown_percent:FiniteFloat=Field(default=0,ge=0,le=100)
 max_drawdown_percent:FiniteFloat=Field(default=20,ge=0,le=100)
 minimum_confidence:FiniteFloat=Field(default=0,ge=0,le=1)
 minimum_net_edge_bps:FiniteFloat=Field(default=0,ge=0,le=100000)
 minimum_reward_risk_ratio:FiniteFloat=Field(default=0,ge=0,le=1000)
 kill_switch_active:bool=Field(default=False,strict=True)
 candidates:list[RiskBudgetCandidate]=Field(min_length=1,max_length=100)

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_portfolio_risk_inputs(cls, values):
  # Prevent bool-to-float coercion for portfolio-level risk controls too.
  numeric_fields = (
   "account_equity", "portfolio_risk_percent", "open_risk_amount",
   "max_position_percent", "max_new_notional_percent",
   "available_margin_amount", "max_total_exposure_percent",
   "existing_exposure_amount", "max_group_exposure_percent",
   "current_drawdown_percent", "max_drawdown_percent",
   "minimum_confidence", "minimum_net_edge_bps", "minimum_reward_risk_ratio",
  )
  if isinstance(values, dict):
   for field in numeric_fields:
    if isinstance(values.get(field), bool):
     raise ValueError(f"{field} must be numeric, not boolean")
  return values

 @model_validator(mode="before")
 @classmethod
 def reject_non_text_group_snapshot_keys(cls, values):
  if isinstance(values, dict):
   groups = values.get("existing_group_exposure_amounts")
   if isinstance(groups, dict) and any(not isinstance(key, str) for key in groups):
    raise ValueError("existing_group_exposure_amounts keys must be text strings")
  return values

 @model_validator(mode="after")
 def require_existing_risk_source(self):
  if self.open_positions is None and self.open_risk_amount is None:
   raise ValueError("open_risk_amount is required unless open_positions are supplied")
  if self.max_total_exposure_percent is not None and self.existing_exposure_amount is None and self.open_positions is None:
   raise ValueError("existing_exposure_amount or open_positions is required when max_total_exposure_percent is set")
  if (self.max_group_exposure_percent is not None
      and not self.existing_group_exposure_amounts
      and self.open_positions is None):
   raise ValueError("existing_group_exposure_amounts or classified open_positions are required when max_group_exposure_percent is set")
  return self

@router.post("/portfolio/correlation-risk")
def portfolio_correlation_risk(payload:PortfolioCorrelationRiskRequest):
 """Assess supplied holdings and abstain on candidate freshness uncertainty."""
 from datetime import datetime, timezone
 try:
  result=assess_portfolio_volatility(
   [item.model_dump() for item in payload.positions],
   payload.correlations,
   max_annualized_volatility=payload.max_annualized_volatility,
   candidate=payload.candidate.model_dump() if payload.candidate else None,
  )
  freshness="NOT_APPLICABLE"
  age_seconds=None
  if payload.candidate is not None:
   freshness="UNVERIFIED"
   if payload.observed_at is not None:
    try:
     observed=datetime.fromisoformat(payload.observed_at.replace("Z","+00:00"))
    except ValueError:
     raise ValueError("observed_at must be a valid ISO-8601 timestamp") from None
    if observed.tzinfo is None or observed.utcoffset() is None:
     raise ValueError("observed_at must include a timezone offset")
    age_seconds=(datetime.now(timezone.utc)-observed.astimezone(timezone.utc)).total_seconds()
    if age_seconds < -30:
     freshness="FUTURE"
    elif age_seconds > payload.max_data_age_seconds:
     freshness="STALE"
    else:
     freshness="FRESH"
   if freshness != "FRESH":
    result["decision"]="NO_TRADE"
    result["reason"]="MARKET_DATA_FRESHNESS_UNVERIFIED" if freshness in ("UNVERIFIED","FUTURE") else "MARKET_DATA_STALE"
  result["freshness_status"]=freshness
  result["observed_at"]=payload.observed_at
  result["data_age_seconds"]=round(age_seconds,3) if age_seconds is not None else None
  result["max_data_age_seconds"]=payload.max_data_age_seconds
  result["orders_created"]=0
  result["live_execution"]=False
  return result
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/portfolio/correlation-guard")
def portfolio_correlation_guard(payload:CorrelationGuardRequest):
 """Screen pairwise concentration; stale or un-timestamped estimates abstain."""
 from datetime import datetime, timezone
 try:
  result=screen_correlated_exposure(
   payload.symbols, payload.correlations,
   max_absolute_correlation=payload.max_absolute_correlation,
  )
  freshness="UNVERIFIED"
  age_seconds=None
  if payload.observed_at is not None:
   try:
    observed=datetime.fromisoformat(payload.observed_at.replace("Z","+00:00"))
   except ValueError:
    raise ValueError("observed_at must be a valid timezone-aware ISO-8601 timestamp") from None
   if observed.tzinfo is None or observed.utcoffset() is None:
    raise ValueError("observed_at must be a valid timezone-aware ISO-8601 timestamp")
   age_seconds=(datetime.now(timezone.utc)-observed.astimezone(timezone.utc)).total_seconds()
   if age_seconds < -30:
    freshness="FUTURE"
   elif age_seconds > payload.max_data_age_seconds:
    freshness="STALE"
   else:
    freshness="FRESH"
  result["freshness_status"]=freshness
  result["observed_at"]=payload.observed_at
  result["data_age_seconds"]=round(age_seconds,3) if age_seconds is not None else None
  result["max_data_age_seconds"]=payload.max_data_age_seconds
  result["orders_created"]=0
  result["live_execution"]=False
  if freshness!="FRESH":
   result["status"]="NO_TRADE"
   result["reason"]="CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED"
   # Do not leave pair-level rows looking actionable when the aggregate
   # screen has abstained. The endpoint is screening-only and creates no orders.
   for pair in result.get("pairs", []):
    pair["decision"]="NO_TRADE"
    pair["gate_reason"]=result["reason"]
  return result
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/portfolio/risk-budget")
def portfolio_risk_budget(payload:PortfolioRiskBudgetRequest):
 """Size candidates using caller risk or fail-closed open-position stop aggregation."""
 try:
  values=payload.model_dump(exclude_none=True)
  # Optional candidate fields must be omitted, not forwarded as explicit None.
  # The allocator accepts absent optional caps and applies portfolio defaults.
  positions=values.pop("open_positions",None)
  if positions is not None:
   stop_risk=summarize_open_stop_risk(positions)
   values["open_stop_risk"]=stop_risk
   if not stop_risk["complete"]:
    # The stop-risk snapshot can be incomplete while exposure classification is
    # still known. Reconcile that snapshot before invoking the allocator, then
    # seed genuinely new candidate groups at zero. This preserves the HALTED
    # result without letting the allocator raise a misleading missing-group 422.
    if values.get("max_group_exposure_percent") is not None:
     derived_groups = {}
     for position in positions:
      group = normalize_exposure_group(str(position.get("exposure_group") or ""))
      if not group:
       raise ValueError("Every open position requires exposure_group when max_group_exposure_percent is set")
      market_value = float(position["quantity"]) * float(position["average_cost"]) * float(position.get("multiplier") or 1)
      derived_groups[group] = derived_groups.get(group, 0.0) + market_value
     supplied_groups = values.get("existing_group_exposure_amounts")
     if supplied_groups is not None:
      normalized_supplied = {}
      for raw_key, raw_amount in supplied_groups.items():
       group_key = normalize_exposure_group(raw_key)
       if not group_key or group_key in normalized_supplied:
        raise ValueError("existing_group_exposure_amounts contains duplicate or blank group keys after normalization")
       normalized_supplied[group_key] = float(raw_amount)
      if set(normalized_supplied) != set(derived_groups) or any(
       abs(normalized_supplied[key] - derived_groups[key]) > 0.01 for key in derived_groups
      ):
       raise ValueError("existing_group_exposure_amounts does not match the classified open_positions snapshot")
     for candidate in values.get("candidates", []):
      candidate_group = candidate.get("exposure_group")
      if isinstance(candidate_group, str) and candidate_group.strip():
       derived_groups.setdefault(normalize_exposure_group(candidate_group), 0.0)
     values["existing_group_exposure_amounts"] = derived_groups
    blocked=allocate_portfolio_risk({**values,"open_risk_amount":0,"kill_switch_active":True})
    blocked["status"]="HALTED"
    blocked["open_stop_risk"]=stop_risk
    blocked["existing_open_risk"]=None
    blocked["remaining_risk_budget"]=None
    blocked["new_risk_allocated"]=0.0
    blocked["halt_reason"]="OPEN_POSITION_STOP_RISK_UNKNOWN"
    for item in blocked["allocations"]:
     item["decision"]="NO_TRADE"
     item["reason"]="OPEN_POSITION_STOP_RISK_UNKNOWN"
     item["units"]=0.0
     item["notional"]=0.0
     item["risk_amount"]=0.0
    return blocked
   derived_open_risk = float(stop_risk["total_stop_risk"])
   supplied_open_risk = values.get("open_risk_amount")
   if supplied_open_risk is not None and abs(float(supplied_open_risk) - derived_open_risk) > 0.01:
    raise ValueError("open_risk_amount does not match the supplied open_positions snapshot")
   values["open_risk_amount"] = derived_open_risk
   if values.get("max_total_exposure_percent") is not None:
    derived_exposure = sum(float(position["quantity"]) * float(position["average_cost"]) * float(position.get("multiplier") or 1) for position in positions)
    supplied_exposure = values.get("existing_exposure_amount")
    if supplied_exposure is not None and abs(float(supplied_exposure) - derived_exposure) > 0.01:
     raise ValueError("existing_exposure_amount does not match the supplied open_positions snapshot")
    values["existing_exposure_amount"] = derived_exposure
   if values.get("max_group_exposure_percent") is not None:
    derived_groups = {}
    for position in positions:
     group = normalize_exposure_group(str(position.get("exposure_group") or ""))
     if not group:
      raise ValueError("Every open position requires exposure_group when max_group_exposure_percent is set")
     market_value = float(position["quantity"]) * float(position["average_cost"]) * float(position.get("multiplier") or 1)
     derived_groups[group] = derived_groups.get(group, 0.0) + market_value
    supplied_groups = values.get("existing_group_exposure_amounts")
    if supplied_groups is not None:
     normalized_supplied = {}
     for raw_key, raw_amount in supplied_groups.items():
      group_key = normalize_exposure_group(raw_key)
      if not group_key or group_key in normalized_supplied:
       raise ValueError("existing_group_exposure_amounts contains duplicate or blank group keys after normalization")
      normalized_supplied[group_key] = float(raw_amount)
     if set(normalized_supplied) != set(derived_groups) or any(
      abs(normalized_supplied[key] - derived_groups[key]) > 0.01 for key in derived_groups
     ):
      raise ValueError("existing_group_exposure_amounts does not match the classified open_positions snapshot")
    # New candidate groups with no holdings are known zero balances. Seed them
    # only after validating the supplied snapshot against current positions.
    for candidate in values.get("candidates", []):
     candidate_group = candidate.get("exposure_group")
     if isinstance(candidate_group, str) and candidate_group.strip():
      derived_groups.setdefault(normalize_exposure_group(candidate_group), 0.0)
    values["existing_group_exposure_amounts"] = derived_groups
   result=allocate_portfolio_risk(values)
   result["open_stop_risk"]=stop_risk
   return result
  values["open_risk_amount"]=float(values["open_risk_amount"])
  return allocate_portfolio_risk(values)
 except (ValueError,StopRiskError) as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None

@router.get("/options/strategies")
def option_strategies():
 return {"strategies":OPTIONS_STRATEGY_CATALOG}

@router.post("/options/analyze")
def options_analyze(payload:OptionsAnalysisRequest):
 try:return analyze_options_strategy(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

def _market_data_store() -> HistoricalOhlcvStore:
 db_path=os.environ.get("FINAI_MARKET_DATA_DB","data/market_data.sqlite3")
 return HistoricalOhlcvStore(Path(db_path))


@router.post("/market-data/import")
def import_market_data(payload:MarketDataImportRequest):
 """Persist a validated user-supplied OHLCV dataset locally; never claims live provenance."""
 try:
  return _market_data_store().import_dataset(
   symbol=payload.symbol,
   asset_class=payload.asset_class,
   timeframe=payload.timeframe,
   source_name=payload.source_name,
   bars=[bar.model_dump() for bar in payload.bars],
  )
 except MarketDataStoreError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None


@router.get("/market-data/datasets")
def list_market_data_datasets(
 symbol:str|None=Query(default=None,max_length=24),
 limit:int=Query(default=50,ge=1,le=100),
):
 try:
  return {"status":"OK","datasets":_market_data_store().list_datasets(symbol=symbol,limit=limit),"live_data":False}
 except MarketDataStoreError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None


@router.get("/market-data/datasets/{dataset_id}")
def get_market_data_dataset(dataset_id:str):
 try:
  result=_market_data_store().get_dataset(dataset_id)
 except MarketDataStoreError as exc:
  status_code=404 if "not found" in str(exc).lower() else 422
  raise HTTPException(status_code=status_code,detail=str(exc)) from None
 if not result["checksum_verified"]:
  raise HTTPException(status_code=409,detail="Stored dataset checksum verification failed.")
 return result


@router.get("/market-data/datasets/{dataset_id}/quality")
def get_market_data_quality(dataset_id:str):
 """Assess local dataset integrity/freshness without asserting source authenticity."""
 try:
  result=_market_data_store().get_dataset(dataset_id)
 except MarketDataStoreError as exc:
  status_code=404 if "not found" in str(exc).lower() else 422
  raise HTTPException(status_code=status_code,detail=str(exc)) from None
 quality=assess_dataset_quality({**result["dataset"],"checksum_verified":result["checksum_verified"]})
 return {"dataset_id":dataset_id,"quality":quality}


@router.get("/status")
def status():
 return {"status":"KEYLESS_ANALYSIS_READY","live_market_data":False,"broker_execution":False,"provider_configured":False,"data_required":"User-supplied or clearly labeled synthetic OHLCV candles","supported_asset_classes":["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"],"options_analysis":"European Black-Scholes-Merton with per-leg expiry and nearest-expiry scenarios; no live quotes, American exercise, margin, assignment or settlement"}
@router.get("/catalog")
def trading_catalog():
 return build_catalog()

@router.get("/strategies")
def strategies():
 return {"strategies":STRATEGIES}
@router.post("/scan")
def scan(payload:ScannerRequest):
 try:return scan_markets(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/pairs/analyze")
def pairs_analyze(payload:PairsAnalysisRequest):
 try:return analyze_pairs(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/pairs/discover")
def pairs_discover(payload:PairsDiscoveryRequest):
 try:return discover_pairs(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/pairs/backtest")
def pairs_backtest(payload:PairsBacktestRequest):
 try:return run_pairs_backtest(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/analyze")
def analyze(payload:AnalysisRequest):
 try:return analyze_market(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None
def _attach_realized_attribution(result: dict, strategy: str) -> dict:
 # Keep attribution on reconciled closed trades only. The single-symbol and
 # portfolio backtest engines both emit symbol, side, costs and net P&L.
 closed=[]
 for trade in result.get("trades", []):
  costs=trade.get("trade_costs")
  net=trade.get("net_pnl")
  if costs is None or net is None:
   raise ValueError("Backtest trade is missing reconciled costs or net P&L.")
  closed.append({
   "symbol":trade.get("symbol") or result.get("symbol"),
   "strategy":strategy,
   "side":trade.get("side"),
   "gross_pnl":float(net)+float(costs),
   "trade_costs":costs,
   "net_pnl":net,
  })
 result["realized_attribution"]={
  "by_symbol":summarize_trade_attribution(closed,"symbol"),
  "by_strategy":summarize_trade_attribution(closed,"strategy"),
  "by_side":summarize_trade_attribution(closed,"side"),
  "gross_basis":"Reconstructed pre-cost gross P&L = net P&L + total recorded execution costs; backtest trade gross_pnl itself uses slippage-adjusted fills.",
 }
 return result

@router.post("/backtest")
def backtest(payload:BacktestRequest):
 try:
  return _attach_realized_attribution(run_backtest(payload.model_dump()), payload.strategy)
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None
@router.post("/walk-forward")
def walk_forward(payload:WalkForwardRequest):
 try:return run_walk_forward(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/execution-sensitivity")
def execution_sensitivity(payload:ExecutionSensitivityRequest):
 try:return run_execution_sensitivity(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/portfolio-backtest")
def portfolio_backtest(payload:PortfolioBacktestRequest):
 try:
  return _attach_realized_attribution(
   run_portfolio_backtest(payload.model_dump()), payload.strategy
  )
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/shared-cash-backtest")
def shared_cash_portfolio_backtest(payload:SharedCashPortfolioBacktestRequest):
 try:
  return _attach_realized_attribution(
   run_shared_cash_portfolio_backtest(payload.model_dump()), payload.strategy
  )
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None


class OrderBookLevelRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 price:FiniteFloat=Field(gt=0,le=1e12)
 size:FiniteFloat=Field(gt=0,le=1e18)

class TwoVenueDepthRequest(FinAIRequestModel):
 """Caller-supplied depth snapshot; never an exchange-authenticated feed."""
 model_config={"extra":"forbid"}
 buy_asks:list[OrderBookLevelRequest]=Field(min_length=1,max_length=100)
 sell_bids:list[OrderBookLevelRequest]=Field(min_length=1,max_length=100)
 quantity:FiniteFloat=Field(gt=0,le=1e12)
 buy_fee_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 sell_fee_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 slippage_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 other_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 funding_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 borrow_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 tax_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 transfer_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 minimum_net_edge_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 buy_observed_at:str=Field(min_length=20,max_length=64)
 instrument:str=Field(min_length=1,max_length=40)
 buy_venue:str=Field(min_length=1,max_length=40)
 sell_venue:str=Field(min_length=1,max_length=40)
 sell_observed_at:str=Field(min_length=20,max_length=64)
 max_quote_age_seconds:FiniteFloat=Field(default=5,gt=0,le=60)
 max_quote_skew_seconds:FiniteFloat=Field(default=1,ge=0,le=10)

 @field_validator("instrument","buy_venue","sell_venue")
 @classmethod
 def normalize_market_identifiers(cls, value):
  # Reject blank/control-character identifiers before they enter audit output.
  # Trim harmless surrounding whitespace so comparisons and logs are canonical.
  # Canonical NFC normalization makes canonically equivalent Unicode labels
  # compare and serialize identically (for example, composed/decomposed accents).
  # NFKC is deliberately avoided: compatibility folding could change a venue's
  # actual identifier rather than merely canonicalizing its Unicode encoding.
  normalized=unicodedata.normalize("NFC", value.strip())
  # Reject Unicode control/format and line-separator characters as well as
  # ASCII controls. This prevents bidi/zero-width/log-injection ambiguity in
  # identifiers copied into audit records; ordinary Unicode letters remain valid.
  unsafe_categories = {"Cc", "Cf", "Cs", "Zl", "Zp"}
  if not normalized or any(unicodedata.category(char) in unsafe_categories for char in normalized):
   raise ValueError("instrument and venue identifiers must be non-empty printable text")
  return normalized

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_depth_inputs(cls, values):
  if isinstance(values,dict):
   numeric=("quantity","buy_fee_bps","sell_fee_bps","slippage_bps","other_cost_bps",
            "funding_cost_bps","borrow_cost_bps","tax_cost_bps","transfer_cost_bps",
            "minimum_net_edge_bps","max_quote_age_seconds","max_quote_skew_seconds")
   for field in numeric:
    if isinstance(values.get(field),bool):
     raise ValueError(f"{field} must be numeric, not boolean")
   for side in ("buy_asks","sell_bids"):
    rows=values.get(side,[])
    for level in rows if isinstance(rows,list) else []:
     if isinstance(level,dict) and any(isinstance(level.get(k),bool) for k in ("price","size")):
      raise ValueError(f"{side} price and size must be numeric, not boolean")
  return values

 @model_validator(mode="after")
 def require_distinct_venues(self):
  if self.buy_venue.strip().casefold()==self.sell_venue.strip().casefold():
   raise ValueError("buy_venue and sell_venue must identify different venues")
  return self

@router.post("/arbitrage/two-venue-depth")
def two_venue_depth(payload:TwoVenueDepthRequest):
 """Research-only depth comparison using server time and mandatory quote timestamps."""
 try:
  result=evaluate_two_venue_depth(
   [level.model_dump() for level in payload.buy_asks],
   [level.model_dump() for level in payload.sell_bids],
   payload.quantity,
   buy_fee_bps=payload.buy_fee_bps,
   sell_fee_bps=payload.sell_fee_bps,
   slippage_bps=payload.slippage_bps,
   other_cost_bps=payload.other_cost_bps,
   funding_cost_bps=payload.funding_cost_bps,
   borrow_cost_bps=payload.borrow_cost_bps,
   tax_cost_bps=payload.tax_cost_bps,
   transfer_cost_bps=payload.transfer_cost_bps,
   minimum_net_edge_bps=payload.minimum_net_edge_bps,
   require_quote_timestamps=True,
   buy_observed_at=payload.buy_observed_at,
   sell_observed_at=payload.sell_observed_at,
   # Never accept a client-provided evaluation clock: it could backdate a
   # stale quote and make it appear fresh.
   now=datetime.now(timezone.utc),
   max_quote_age_seconds=payload.max_quote_age_seconds,
   max_quote_skew_seconds=payload.max_quote_skew_seconds,
  )
  result.update({
   "instrument":payload.instrument,
   "buy_venue":payload.buy_venue,
   "sell_venue":payload.sell_venue,
   "status":"RESEARCH_ONLY",
   "data_source":"CALLER_SUPPLIED_UNVERIFIED_ORDER_BOOK",
   "live_market_data":False,
   "broker_execution":False,
  })
  return result
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None

class StrategySuitabilityRequest(FinAIRequestModel):
 """Evidence-and-cost gate; timestamps are evaluated against server UTC time."""
 model_config={"extra":"forbid"}
 strategy_id:str=Field(min_length=1,max_length=80)
 observed_at:datetime|None=None
 max_age_seconds:FiniteFloat=Field(default=300,gt=0,le=86400)
 gross_edge_bps:FiniteFloat=Field(ge=-100000,le=100000)
 fee_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 slippage_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 other_cost_bps:FiniteFloat=Field(default=0,ge=0,le=10000)
 risk_required:FiniteFloat=Field(default=0,ge=0,le=1e15)
 risk_available:FiniteFloat=Field(default=0,ge=0,le=1e15)
 required_metadata:list[str]=Field(default_factory=list,max_length=30)
 available_metadata:list[str]=Field(default_factory=list,max_length=30)
 event_context_required:StrictBool=False
 event_context_available:StrictBool=False
 event_context_observed_at:datetime|None=None
 max_event_context_age_seconds:FiniteFloat=Field(default=900,gt=0,le=86400)
 minimum_net_edge_bps:FiniteFloat=Field(default=0,ge=0,le=100000)
 confidence_score:FiniteFloat|None=Field(default=None,ge=0,le=1)
 minimum_confidence:FiniteFloat=Field(default=0,ge=0,le=1)
 kill_switch_active:StrictBool=False
 current_drawdown_percent:FiniteFloat=Field(default=0,ge=0,le=100)
 max_drawdown_percent:FiniteFloat=Field(default=100,ge=0,le=100)

 @model_validator(mode="after")
 def validate_event_evidence_timestamp(self):
  if self.event_context_required and self.event_context_available:
   if self.event_context_observed_at is None:
    raise ValueError("available required event context must include event_context_observed_at")
   if self.event_context_observed_at.tzinfo is None or self.event_context_observed_at.utcoffset() is None:
    raise ValueError("event_context_observed_at must include a timezone")
  return self

 @field_validator("strategy_id")
 @classmethod
 def normalize_strategy_id(cls,value):
  normalized=value.strip()
  if not normalized or any(unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in normalized):
   raise ValueError("strategy_id must be non-empty printable text")
  return normalized

 @field_validator("required_metadata","available_metadata")
 @classmethod
 def normalize_metadata(cls,values):
  normalized=[item.strip() for item in values]
  if any(not item or len(item)>80 for item in normalized):
   raise ValueError("metadata names must be non-empty and at most 80 characters")
  if len({item.casefold() for item in normalized})!=len(normalized):
   raise ValueError("metadata names must be unique")
  return normalized


class StrategySuitabilityCompareRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 candidates:list[StrategySuitabilityRequest]=Field(min_length=1,max_length=20)

 @field_validator("candidates")
 @classmethod
 def require_unique_strategy_ids(cls,values):
  ids=[item.strategy_id.casefold() for item in values]
  if len(set(ids))!=len(ids):
   raise ValueError("candidate strategy_id values must be unique")
  return values


@router.post("/suitability/evaluate")
def evaluate_strategy_suitability(payload:StrategySuitabilityRequest):
 """Fail-closed research/paper suitability decision; never an order authorization."""
 try:
  # Use one server clock instant for both the gate and its evidence diagnostics.
  # A second clock read could cross a freshness boundary and make the response
  # disagree with the decision made moments earlier.
  evaluated_at=datetime.now(timezone.utc)
  decision=evaluate_suitability(SuitabilityInput(
   strategy_id=payload.strategy_id,
   observed_at=payload.observed_at,
   evaluated_at=evaluated_at,
   max_age_seconds=payload.max_age_seconds,
   gross_edge_bps=payload.gross_edge_bps,
   fee_bps=payload.fee_bps,
   slippage_bps=payload.slippage_bps,
   other_cost_bps=payload.other_cost_bps,
   risk_required=payload.risk_required,
   risk_available=payload.risk_available,
   required_metadata=tuple(payload.required_metadata),
   available_metadata=tuple(payload.available_metadata),
   event_context_required=payload.event_context_required,
   event_context_available=(
    payload.event_context_available
    and payload.event_context_observed_at is not None
    and -30 <= (evaluated_at-payload.event_context_observed_at.astimezone(timezone.utc)).total_seconds()
    <= payload.max_event_context_age_seconds
   ),
   minimum_net_edge_bps=payload.minimum_net_edge_bps,
   confidence_score=payload.confidence_score,
   minimum_confidence=payload.minimum_confidence,
   kill_switch_active=payload.kill_switch_active,
   current_drawdown_percent=payload.current_drawdown_percent,
   max_drawdown_percent=payload.max_drawdown_percent,
  ))
  event_age = (
   (evaluated_at-payload.event_context_observed_at.astimezone(timezone.utc)).total_seconds()
   if payload.event_context_observed_at is not None else None
  )
  event_fresh = (
   payload.event_context_available
   and event_age is not None
   and -30 <= event_age <= payload.max_event_context_age_seconds
  )
  event_reasons = []
  if payload.event_context_required:
   if not payload.event_context_available:
    event_reasons.append("EVENT_CONTEXT_UNAVAILABLE")
   elif event_age is None:
    event_reasons.append("EVENT_CONTEXT_TIMESTAMP_MISSING")
   elif event_age < -30:
    event_reasons.append("EVENT_CONTEXT_TIMESTAMP_IN_FUTURE")
   elif event_age > payload.max_event_context_age_seconds:
    event_reasons.append("EVENT_CONTEXT_STALE")
  reasons = list(dict.fromkeys([*decision.reasons, *event_reasons]))
  recommendation = "NO_TRADE" if reasons else decision.recommendation
  return {
   **decision.__dict__,
   "reasons": reasons,
   "recommendation": recommendation,
   "event_context_evidence": {
    "required":payload.event_context_required,
    "caller_available":payload.event_context_available,
    "observed_at":payload.event_context_observed_at.isoformat() if payload.event_context_observed_at else None,
    "age_seconds":event_age,
    "max_age_seconds":payload.max_event_context_age_seconds,
    "fresh":event_fresh if payload.event_context_required else None,
    "source_authenticated":False,
   },
   "status":"RESEARCH_ONLY",
   "confidence_semantics":"Caller-supplied uncalibrated score only; not a probability, forecast or alpha estimate.",
   "live_market_data":False,
   "broker_execution":False,
   "disclaimer":"TRADE_CANDIDATE permits further research or paper review only. It is not a trade signal, order authorization or guarantee. All evidence and cost inputs remain caller-supplied and unverified.",
  }
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None


class TradingAlertCreateRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 condition:Literal["AT_OR_ABOVE","AT_OR_BELOW"]
 threshold:FiniteFloat=Field(gt=0,le=1e12)
 label:str=Field(default="",max_length=120)

class TradingAlertMarkRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 price:FiniteFloat=Field(gt=0,le=1e12)
 observed_at:str=Field(min_length=20,max_length=64)
 source:Literal["user_provided","synthetic_demo"]="user_provided"

def _trading_alert_store():
 # Alert rules share the local paper database file, but use independent tables.
 # No market provider or brokerage credentials are required.
 return TradingAlertStore(os.environ.get("FINAI_PAPER_DB","data/paper_trading.sqlite3"))

def _alert_error(exc:TradingAlertError):
 if isinstance(exc,TradingAlertNotFoundError):
  raise HTTPException(status_code=404,detail=str(exc)) from None
 if isinstance(exc,TradingAlertConflictError):
  raise HTTPException(status_code=409,detail=str(exc)) from None
 raise HTTPException(status_code=422,detail=str(exc)) from None

@router.get("/alerts")
def trading_alerts(limit:int=Query(default=100,ge=1,le=200)):
 store=_trading_alert_store()
 return {
  "status":"READY",
  "alerts":store.list_alerts(limit),
  "events":store.list_events(limit),
  "data_source":"USER_MARKS_AND_PAPER_FILLS",
  "live_market_data":False,
  "broker_execution":False,
  "disclaimer":"Rules persist locally and are evaluated against explicit timestamped user/synthetic marks or a newly committed simulated paper fill for the same symbol. No quote polling, push delivery or broker execution is provided."
 }

@router.post("/alerts")
def create_trading_alert(payload:TradingAlertCreateRequest):
 try:
  entry=_trading_alert_store().create(payload.model_dump())
  return {"status":"CREATED","alert":entry,"disclaimer":"The alert is stored locally. It evaluates when you submit a timestamped mark or a new simulated paper fill is recorded for this symbol."}
 except TradingAlertError as exc:
  _alert_error(exc)

@router.post("/alerts/evaluate")
def evaluate_trading_alerts(payload:TradingAlertMarkRequest):
 try:
  return _trading_alert_store().evaluate_mark(payload.model_dump())
 except TradingAlertError as exc:
  _alert_error(exc)

@router.post("/alerts/{alert_id}/rearm")
def rearm_trading_alert(alert_id:int):
 try:
  return {"status":"REARMED","alert":_trading_alert_store().rearm(alert_id),"disclaimer":"The last mark is retained as the crossing baseline. The condition must become false and then true again before another trigger."}
 except TradingAlertError as exc:
  _alert_error(exc)

@router.post("/alerts/{alert_id}/cancel")
def cancel_trading_alert(alert_id:int):
 try:
  return {"status":"CANCELLED","alert":_trading_alert_store().cancel(alert_id)}
 except TradingAlertError as exc:
  _alert_error(exc)


class IpoDiligenceRequest(FinAIRequestModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 exchange:str|None=Field(default=None,min_length=2,max_length=24)
 offer_price_low:FiniteFloat|None=Field(default=None,gt=0,le=1e9,strict=True)
 offer_price_high:FiniteFloat|None=Field(default=None,gt=0,le=1e9,strict=True)
 issue_size_crore:FiniteFloat|None=Field(default=None,gt=0,le=1e9,strict=True)
 fresh_issue_percent:FiniteFloat|None=Field(default=None,ge=0,le=100,strict=True)
 revenue_growth_percent:FiniteFloat|None=Field(default=None,ge=-100,le=10000,strict=True)
 ebitda_margin_percent:FiniteFloat|None=Field(default=None,ge=-100,le=100,strict=True)
 debt_to_equity:FiniteFloat|None=Field(default=None,ge=0,le=10000,strict=True)
 promoter_lockup_days:FiniteFloat|None=Field(default=None,ge=0,le=36500,strict=True)
 use_of_proceeds_disclosed:bool|None=Field(default=None,strict=True)
 audited_financials_available:bool|None=Field(default=None,strict=True)
 risk_factors_disclosed:bool|None=Field(default=None,strict=True)

 @field_validator("exchange")
 @classmethod
 def normalize_exchange(cls,value):
  return value.strip().upper() if value else value

 @model_validator(mode="after")
 def validate_offer_range(self):
  if self.offer_price_low is not None and self.offer_price_high is not None and self.offer_price_high < self.offer_price_low:
   raise ValueError("offer_price_high must be greater than or equal to offer_price_low")
  return self


@router.get("/model-selection")
def trading_model_selection(
 task:str=Query(...,min_length=2,max_length=40),
 profile:str=Query(default="BALANCED",min_length=3,max_length=16),
):
 """Explain selection; provider readiness is server-owned and not caller asserted."""
 from finai_intelligence.model_selection import select_engine
 try:
  # Never trust a browser/query parameter to claim hosted capacity is healthy.
  # Until a server-side provider health registry is wired, hosted inference is unavailable.
  return select_engine(task,profile,hosted_provider_available=False)
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None


@router.post("/suitability/compare")
def compare_strategy_suitability(payload:StrategySuitabilityCompareRequest):
 """Compare candidate strategies under identical fail-closed suitability rules.

 This ranks only caller-supplied edge estimates. It does not estimate alpha,
 authenticate market data, or authorize paper/live orders.
 """
 evaluated=[]
 try:
  now=datetime.now(timezone.utc)
  for candidate in payload.candidates:
   decision=evaluate_suitability(SuitabilityInput(
    strategy_id=candidate.strategy_id,
    observed_at=candidate.observed_at,
    evaluated_at=now,
    max_age_seconds=candidate.max_age_seconds,
    gross_edge_bps=candidate.gross_edge_bps,
    fee_bps=candidate.fee_bps,
    slippage_bps=candidate.slippage_bps,
    other_cost_bps=candidate.other_cost_bps,
    risk_required=candidate.risk_required,
    risk_available=candidate.risk_available,
    required_metadata=tuple(candidate.required_metadata),
    available_metadata=tuple(candidate.available_metadata),
    event_context_required=candidate.event_context_required,
    event_context_available=(
     candidate.event_context_available
     and candidate.event_context_observed_at is not None
     and -30 <= (now-candidate.event_context_observed_at.astimezone(timezone.utc)).total_seconds()
     <= candidate.max_event_context_age_seconds
    ),
    minimum_net_edge_bps=candidate.minimum_net_edge_bps,
    confidence_score=candidate.confidence_score,
    minimum_confidence=candidate.minimum_confidence,
    kill_switch_active=candidate.kill_switch_active,
    current_drawdown_percent=candidate.current_drawdown_percent,
    max_drawdown_percent=candidate.max_drawdown_percent,
   ))
   evaluated.append(decision)
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None
 eligible=sorted(
  (item for item in evaluated if item.recommendation=="TRADE_CANDIDATE"),
  key=lambda item:(-(item.net_edge_bps or 0.0),item.strategy_id.casefold()),
 )
 abstained=sorted(
  (item for item in evaluated if item.recommendation=="NO_TRADE"),
  key=lambda item:item.strategy_id.casefold(),
 )
 return {
  "recommendation":"NO_TRADE" if not eligible else "RESEARCH_CANDIDATE",
  "ranked_candidates":[item.__dict__ for item in eligible],
  "abstentions":[item.__dict__ for item in abstained],
  "candidate_count":len(evaluated),
  "eligible_count":len(eligible),
  "ranking_basis":"Net edge after caller-supplied fees, slippage and other costs; ties use normalized strategy ID.",
  "evidence_semantics":"All edge, cost, metadata, event-context and risk inputs are caller-supplied. No alpha or probability is estimated.",
  "status":"RESEARCH_ONLY",
  "live_market_data":False,
  "broker_execution":False,
  "disclaimer":"A ranked research candidate is not a signal guarantee, paper order, live order authorization or investment advice. NO_TRADE is the default when every candidate fails a gate.",
 }

@router.post("/ipo/diligence")
def ipo_diligence(payload:IpoDiligenceRequest):
 """Evidence-completeness checklist; never a valuation or IPO trade signal."""
 try:
  return analyze_ipo_diligence(payload.model_dump(exclude_none=True))
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None


class ProbabilityCalibrationRequest(FinAIRequestModel):
 """Historical forecast outcomes for calibration diagnostics; not a predictor."""
 model_config={"extra":"forbid"}
 predicted_probabilities:list[FiniteFloat]=Field(min_length=20,max_length=10000)
 outcomes:list[int]=Field(min_length=20,max_length=10000)
 bins:int=Field(default=10,ge=2,le=20,strict=True)

 @model_validator(mode="before")
 @classmethod
 def reject_boolean_and_non_binary_outcomes(cls,values):
  if isinstance(values,dict):
   outcomes=values.get("outcomes")
   if isinstance(outcomes,list) and any(type(item) is not int or item not in (0,1) for item in outcomes):
    raise ValueError("outcomes must contain only integer 0 or 1 values")
   probabilities=values.get("predicted_probabilities")
   if isinstance(probabilities,list) and any(isinstance(item,bool) for item in probabilities):
    raise ValueError("predicted_probabilities must be numeric, not boolean")
  return values

 @model_validator(mode="after")
 def validate_aligned_samples(self):
  if len(self.predicted_probabilities)!=len(self.outcomes):
   raise ValueError("predicted_probabilities and outcomes must have equal length")
  return self


@router.post("/calibration/evaluate")
def evaluate_probability_calibration_api(payload:ProbabilityCalibrationRequest):
 """Evaluate out-of-sample probability forecasts against realized binary outcomes."""
 try:
  result=evaluate_probability_calibration(
   payload.predicted_probabilities,payload.outcomes,bins=payload.bins
  )
  return {
   **result,
   "status":"HISTORICAL_DIAGNOSTIC_ONLY",
   "forecast_source":"CALLER_SUPPLIED",
   "live_market_data":False,
   "broker_execution":False,
   "limitations":[
    "Requires genuinely out-of-sample, chronologically aligned forecasts and outcomes.",
    "Calibration metrics do not establish profitability, causal validity or future performance.",
    "No calibration mapping is fitted or applied; this endpoint only measures reliability.",
    "Results are sensitive to sample size, base rate, regime changes and bin selection."
   ]
  }
 except ValueError as exc:
  raise HTTPException(status_code=422,detail=str(exc)) from None
