from datetime import datetime

import pytest

from portfolio.workspace_store import PortfolioWorkspaceError, PortfolioWorkspaceStore


def sample_holding(**overrides):
    return {
        "name": "NIFTY ETF",
        "quantity": 12.5,
        "current_price": 225.40,
        "cost_basis": 2700.0,
        "sector": "Index",
        "asset_class": "ETF",
        **overrides,
    }


def make_store(tmp_path):
    return PortfolioWorkspaceStore(tmp_path / "portfolio_workspace.sqlite3")


def test_holding_persists_across_store_instances(tmp_path):
    store = make_store(tmp_path)
    saved = store.add_holding(sample_holding())
    reloaded = make_store(tmp_path).list_holdings()
    assert len(reloaded) == 1
    assert reloaded[0]["holding_id"] == saved["holding_id"]
    assert reloaded[0]["name"] == "NIFTY ETF"
    assert reloaded[0]["price_source"] == "USER_SUPPLIED"
    assert reloaded[0]["live_price"] is False
    assert datetime.fromisoformat(reloaded[0]["created_at"]).tzinfo is not None


def test_update_holding_changes_values_and_preserves_identity(tmp_path):
    store = make_store(tmp_path)
    saved = store.add_holding(sample_holding())
    updated = store.update_holding(saved["holding_id"], sample_holding(
        quantity=20, current_price=230.0, cost_basis=4000.0, sector="Broad Market"
    ))
    assert updated["holding_id"] == saved["holding_id"]
    assert updated["quantity"] == 20
    assert updated["current_price"] == 230
    assert updated["sector"] == "Broad Market"
    assert updated["updated_at"] >= saved["updated_at"]


def test_delete_and_clear_holdings_are_scoped_and_counted(tmp_path):
    store = make_store(tmp_path)
    first = store.add_holding(sample_holding())
    second = store.add_holding(sample_holding(name="BANK ETF"))
    store.delete_holding(first["holding_id"])
    assert [item["holding_id"] for item in store.list_holdings()] == [second["holding_id"]]
    assert store.clear_holdings() == 1
    assert store.list_holdings() == []
    assert store.clear_holdings() == 0


@pytest.mark.parametrize("payload, message", [
    (sample_holding(quantity=True), "boolean"),
    (sample_holding(current_price=float("nan")), "bounds"),
    (sample_holding(quantity=0), "bounds"),
    (sample_holding(cost_basis=-1), "bounds"),
    (sample_holding(sector="Unclassified"), "reserved"),
    (sample_holding(name="  "), "required"),
    (sample_holding(name="x" * 81), "80 characters"),
])
def test_invalid_holdings_are_rejected(tmp_path, payload, message):
    with pytest.raises(PortfolioWorkspaceError, match=message):
        make_store(tmp_path).add_holding(payload)


def test_missing_update_and_delete_are_reported(tmp_path):
    store = make_store(tmp_path)
    with pytest.raises(PortfolioWorkspaceError, match="not found"):
        store.update_holding(999, sample_holding())
    with pytest.raises(PortfolioWorkspaceError, match="not found"):
        store.delete_holding(999)
