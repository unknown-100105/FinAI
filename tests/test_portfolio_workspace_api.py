from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def holding(**overrides):
    return {
        "name": "NIFTY ETF",
        "quantity": 10,
        "current_price": 225.50,
        "cost_basis": 2100,
        "sector": "Index",
        "asset_class": "ETF",
        **overrides,
    }


def test_portfolio_workspace_crud_persists_across_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PORTFOLIO_DB", str(tmp_path / "portfolio.sqlite3"))

    created = client.post("/api/v1/portfolio/workspace/holdings", json=holding())
    assert created.status_code == 200, created.text
    item = created.json()["holding"]
    assert created.json()["status"] == "CREATED"
    assert item["price_source"] == "USER_SUPPLIED"
    assert item["live_price"] is False

    listed = client.get("/api/v1/portfolio/workspace/holdings")
    assert listed.status_code == 200
    assert listed.json()["holding_count"] == 1
    assert listed.json()["holdings"][0]["holding_id"] == item["holding_id"]
    assert listed.json()["live_prices"] is False
    assert listed.json()["broker_connected"] is False

    updated = client.put(
        f"/api/v1/portfolio/workspace/holdings/{item['holding_id']}",
        json=holding(quantity=20, current_price=230),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["holding"]["quantity"] == 20

    deleted = client.delete(f"/api/v1/portfolio/workspace/holdings/{item['holding_id']}")
    assert deleted.status_code == 200
    assert client.get("/api/v1/portfolio/workspace/holdings").json()["holding_count"] == 0


def test_clear_requires_explicit_confirmation_and_only_clears_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PORTFOLIO_DB", str(tmp_path / "portfolio.sqlite3"))
    client.post("/api/v1/portfolio/workspace/holdings", json=holding())
    denied = client.post("/api/v1/portfolio/workspace/holdings/clear", json={"confirm": False})
    assert denied.status_code == 400
    assert client.get("/api/v1/portfolio/workspace/holdings").json()["holding_count"] == 1

    cleared = client.post("/api/v1/portfolio/workspace/holdings/clear", json={"confirm": True})
    assert cleared.status_code == 200
    assert cleared.json()["deleted_count"] == 1
    assert "Paper-trading history was not changed" in cleared.json()["message"]


def test_workspace_rejects_boolean_numeric_values_and_untrusted_labels(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PORTFOLIO_DB", str(tmp_path / "portfolio.sqlite3"))
    for key in ("quantity", "current_price", "cost_basis"):
        response = client.post("/api/v1/portfolio/workspace/holdings", json=holding(**{key: True}))
        assert response.status_code == 422, (key, response.text)

    response = client.post("/api/v1/portfolio/workspace/holdings", json=holding(sector="Unclassified"))
    assert response.status_code == 422
    assert client.get("/api/v1/portfolio/workspace/holdings").json()["holding_count"] == 0


def test_workspace_rejects_unknown_fields_and_missing_ids(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PORTFOLIO_DB", str(tmp_path / "portfolio.sqlite3"))
    assert client.post(
        "/api/v1/portfolio/workspace/holdings",
        json={**holding(), "live_price": True},
    ).status_code == 422
    assert client.put(
        "/api/v1/portfolio/workspace/holdings/999",
        json=holding(),
    ).status_code == 404
    assert client.delete("/api/v1/portfolio/workspace/holdings/999").status_code == 404
