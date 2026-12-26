from trading_intelligence.catalog import (
    ASSET_CLASS_CATALOG,
    STRATEGY_CATALOG,
    TRADING_STYLE_CATALOG,
    build_catalog,
)


def test_market_strategy_and_style_catalogue_references_are_closed():
    asset_ids = [item["id"] for item in ASSET_CLASS_CATALOG]
    strategy_ids = [item["id"] for item in STRATEGY_CATALOG]
    style_ids = [item["id"] for item in TRADING_STYLE_CATALOG]

    assert len(asset_ids) == len(set(asset_ids))
    assert len(strategy_ids) == len(set(strategy_ids))
    assert len(style_ids) == len(set(style_ids))

    known_assets = set(asset_ids)
    known_styles = set(style_ids)
    known_strategies = set(strategy_ids)

    for strategy in STRATEGY_CATALOG:
        assert strategy["asset_classes"]
        assert set(strategy["asset_classes"]) <= known_assets
        assert strategy["styles"]
        assert set(strategy["styles"]) <= known_styles
        assert strategy["status"] in {
            "implemented", "implemented_limited", "research_only",
            "provider_required", "deferred",
        }

    for style in TRADING_STYLE_CATALOG:
        assert style["strategy_ids"]
        assert set(style["strategy_ids"]) <= known_strategies


def test_catalogue_keeps_primary_market_and_options_separate_and_live_execution_off():
    catalogue = build_catalog()
    assets = {item["id"]: item for item in catalogue["market_taxonomy"]}

    assert assets["PRIMARY_MARKET"]["tradable_directly"] is False
    assert "IPO_OFFERING" in assets["PRIMARY_MARKET"]["instrument_types"]
    assert "OPTION_CONTRACT" in assets["OPTIONS"]["instrument_types"]
    assert catalogue["execution_policy"]["live_brokerage_enabled"] is False
    assert catalogue["execution_policy"]["scalping_live_execution_enabled"] is False
    assert catalogue["execution_policy"]["arbitrage_realtime_enabled"] is False
    assert catalogue["unresolved_terms"]["EPO"]


def test_unresolved_user_terms_are_preserved_without_silent_aliasing():
    unresolved = build_catalog()["unresolved_terms"]

    assert {"EPO", "stair", "STAI"} <= set(unresolved)
    assert "not confirmed" in unresolved["stair"]
    assert "not assumed" in unresolved["stair"]
    assert "unresolved" in unresolved["STAI"].lower()
