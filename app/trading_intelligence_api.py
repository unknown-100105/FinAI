"""Keyless Trading Intelligence endpoints for caller-supplied candles."""
from __future__ import annotations
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field,FiniteFloat
from trading_intelligence.engine import STRATEGIES,analyze_market
from trading_intelligence.backtest import run_backtest
from trading_intelligence.walk_forward import run_walk_forward
from trading_intelligence.sensitivity import run_execution_sensitivity
from trading_intelligence.portfolio_backtest import run_portfolio_backtest
from trading_intelligence.shared_cash_portfolio import run_shared_cash_portfolio_backtest
router=APIRouter(prefix="/api/v1/trading-intelligence",tags=["trading-intelligence"])
class Candle(BaseModel):
 model_config={"extra":"forbid"}
 open:FiniteFloat=Field(gt=0,le=1e12)
 high:FiniteFloat=Field(gt=0,le=1e12)
 low:FiniteFloat=Field(gt=0,le=1e12)
 close:FiniteFloat=Field(gt=0,le=1e12)
 volume:FiniteFloat=Field(ge=0,le=1e18)
 timestamp:str|None=Field(default=None,max_length=64)
class AnalysisRequest(BaseModel):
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

class BacktestRequest(BaseModel):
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
 bars:list[Candle]=Field(min_length=50,max_length=2000)

class WalkForwardRequest(BacktestRequest):
 folds:int=Field(default=3,ge=2,le=5)
 warmup_bars:int=Field(default=50,ge=50,le=500)

class SensitivityScenario(BaseModel):
 model_config={"extra":"forbid"}
 name:str=Field(min_length=1,max_length=40)
 risk_percent:FiniteFloat|None=Field(default=None,gt=0,le=2)
 max_position_percent:FiniteFloat|None=Field(default=None,gt=0,le=100)
 transaction_cost_bps:FiniteFloat|None=Field(default=None,ge=0,le=5000)
 slippage_bps:FiniteFloat|None=Field(default=None,ge=0,le=5000)

class ExecutionSensitivityRequest(BacktestRequest):
 scenarios:list[SensitivityScenario]=Field(min_length=1,max_length=6)

class PortfolioBacktestInstrument(BaseModel):
 model_config={"extra":"forbid"}
 symbol:str=Field(min_length=1,max_length=24)
 asset_class:Literal["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO"]="EQUITY"
 sector:str|None=Field(default=None,max_length=64,strict=True)
 issuer:str|None=Field(default=None,max_length=64,strict=True)
 bars:list[Candle]=Field(min_length=50,max_length=2000)

class PortfolioBacktestRequest(BaseModel):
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

@router.get("/status")
def status():
 return {"status":"KEYLESS_ANALYSIS_READY","live_market_data":False,"broker_execution":False,"provider_configured":False,"data_required":"User-supplied or clearly labeled synthetic OHLCV candles","supported_asset_classes":["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"],"options_analysis":"NO_TRADE until contract metadata and analytics are implemented"}
@router.get("/strategies")
def strategies():
 return {"strategies":STRATEGIES}
@router.post("/analyze")
def analyze(payload:AnalysisRequest):
 try:return analyze_market(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None
@router.post("/backtest")
def backtest(payload:BacktestRequest):
 try:return run_backtest(payload.model_dump())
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
 try:return run_portfolio_backtest(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None

@router.post("/shared-cash-backtest")
def shared_cash_portfolio_backtest(payload:SharedCashPortfolioBacktestRequest):
 try:return run_shared_cash_portfolio_backtest(payload.model_dump())
 except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from None
