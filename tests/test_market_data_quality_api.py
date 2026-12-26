from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
from app import trading_intelligence_api


client = TestClient(app)


class FakeStore:
    def get_dataset(self, dataset_id):
        now = datetime.now(timezone.utc)
        return {
            "dataset": {
                "dataset_id": dataset_id,
                "timeframe": "1d",
                "gap_count": 0,
                "bar_count": 100,
                "last_timestamp": (now - timedelta(hours=1)).isoformat(),
                "source_type": "USER_PROVIDED",
            },
            "checksum_verified": True,
            "live_data": False,
            "bars": [],
        }


def test_market_data_quality_endpoint_is_explicitly_research_only(monkeypatch):
    monkeypatch.setattr(trading_intelligence_api, "_market_data_store", lambda: FakeStore())
    dataset_id = "a" * 64
    response = client.get(f"/api/v1/trading-intelligence/market-data/datasets/{dataset_id}/quality")
    assert response.status_code == 200
    quality = response.json()["quality"]
    assert quality["status"] == "HISTORICAL_RESEARCH_ONLY"
    assert quality["eligible_for_backtest"] is True
    assert quality["eligible_for_live_signals"] is False
    assert quality["live_data"] is False


def test_market_data_quality_endpoint_reports_stale_dataset(monkeypatch):
    class StaleStore(FakeStore):
        def get_dataset(self, dataset_id):
            result = super().get_dataset(dataset_id)
            result["dataset"]["last_timestamp"] = (
                datetime.now(timezone.utc) - timedelta(days=14)
            ).isoformat()
            return result

    monkeypatch.setattr(trading_intelligence_api, "_market_data_store", lambda: StaleStore())
    response = client.get(
        f"/api/v1/trading-intelligence/market-data/datasets/{'b' * 64}/quality"
    )
    assert response.status_code == 200
    assert response.json()["quality"]["status"] == "STALE"
