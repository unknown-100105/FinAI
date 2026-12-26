"""Read-only market-data provider capability endpoint."""
from fastapi import APIRouter
from trading_intelligence.provider_catalog import list_market_data_provider_options

router = APIRouter(prefix="/api/v1/trading-intelligence", tags=["trading-intelligence"])


@router.get("/market-data/providers")
def market_data_provider_options():
    """Expose sourced free-tier constraints without claiming providers are configured."""
    return list_market_data_provider_options()
