from trading_intelligence.catalog import build_catalog


def test_primary_market_ipo_is_distinct_from_secondary_cash_equity():
    catalog = build_catalog()
    classes = {item["id"]: item for item in catalog["market_taxonomy"]}

    assert "IPO_NEW_LISTING" not in classes["EQUITY"]["instrument_types"]
    assert classes["EQUITY"]["instrument_types"] == ["CASH_SHARE"]

    primary = classes["PRIMARY_MARKET"]
    assert primary["instrument_types"] == ["IPO_OFFERING", "NEW_LISTING_ALLOCATION"]
    assert primary["tradable_directly"] is False
    assert "prospectus_filings" in primary["additional_metadata"]
    assert "allotment_and_listing_dates" in primary["additional_metadata"]


def test_ipo_diligence_strategy_remains_separate_and_non_signal():
    catalog = build_catalog()
    strategy = next(item for item in catalog["strategies"] if item["id"] == "ipo_new_listing")

    assert strategy["asset_classes"] == ["PRIMARY_MARKET"]
    assert strategy["status"] == "implemented_limited"
    assert "prospectus" in strategy["description"].lower()
    assert "allocation" in strategy["risk_disclosure"].lower()
