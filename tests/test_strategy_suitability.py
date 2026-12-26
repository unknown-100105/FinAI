from datetime import datetime, timedelta, timezone
import pytest

from trading_intelligence.strategy_suitability import rank_strategy_candidates


def context(**overrides):
    value = {
        "asset_class": "equity", "regime": "trending", "data_status": "VALID",
        "observed_age_seconds": 10, "max_data_age_seconds": 60,
    }
    value.update(overrides)
    return value


def candidate(**overrides):
    value = {
        "style": "trend_following", "expected_edge_bps": 30,
        "estimated_cost_bps": 5, "confidence": 0.8,
        "liquidity_score": 0.9, "risk_approved": True, "desired_quantity": 1, "estimated_slippage_bps": 0,
    }
    value.update(overrides)
    return value


def test_ranks_suitable_candidate_but_never_calls_it_an_order():
    result = rank_strategy_candidates(context(), [candidate()])
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["selected_candidate_index"] == 0
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"
    assert "order" in result["limitations"][-1].lower()


@pytest.mark.parametrize("changes,reason", [
    ({"data_status": "STALE"}, "MARKET_DATA_NOT_VALID"),
    ({"observed_age_seconds": 61}, "MARKET_DATA_STALE_OR_INVALID"),
    ({"observed_age_seconds": None}, "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
    ({"regime": "unknown"}, "MARKET_REGIME_UNKNOWN"),
    ({"asset_class": "unlisted"}, "ASSET_CLASS_UNSUPPORTED_OR_UNKNOWN"),
])
def test_global_data_and_context_gates_force_no_trade(changes, reason):
    result = rank_strategy_candidates(context(**changes), [candidate()])
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("observed_at,reason", [
    ((datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat(), "MARKET_DATA_STALE_OR_INVALID"),
    ((datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat(), "MARKET_DATA_FRESHNESS_UNVERIFIED"),
    ("2026-12-08T12:00:00", "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
    ("not-a-timestamp", "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
])
def test_observation_timestamp_overrides_caller_age_assertion(observed_at, reason):
    result = rank_strategy_candidates(
        context(observed_at=observed_at, observed_age_seconds=1), [candidate()]
    )
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


def test_fresh_observation_timestamp_is_accepted():
    observed_at = datetime.now(timezone.utc).isoformat()
    result = rank_strategy_candidates(
        context(observed_at=observed_at, observed_age_seconds=9999), [candidate()]
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


def test_costs_overwhelm_edge_and_risk_denial_force_no_trade():
    result = rank_strategy_candidates(
        context(),
        [candidate(expected_edge_bps=8, estimated_cost_bps=9), candidate(risk_approved=False)],
    )
    assert result["decision"] == "NO_TRADE"
    by_style = {item["candidate_index"]: item for item in result["ranked_candidates"]}
    assert "NET_EDGE_INSUFFICIENT_AFTER_COSTS" in by_style[0]["reasons"]
    assert "RISK_NOT_APPROVED" in by_style[1]["reasons"]


def test_scalping_is_explicitly_research_only():
    result = rank_strategy_candidates(context(), [candidate(style="scalping_research")])
    assert result["ranked_candidates"][0]["status"] == "NO_TRADE"
    assert "RESEARCH_SIMULATION_ONLY" in result["ranked_candidates"][0]["reasons"]


def test_unknown_strategy_is_retained_as_explicit_no_trade():
    result = rank_strategy_candidates(context(), [candidate(style="mystery")])
    assert result["decision"] == "NO_TRADE"
    assert len(result["ranked_candidates"]) == 1
    item = result["ranked_candidates"][0]
    assert item["style"] == "mystery"
    assert item["status"] == "NO_TRADE"
    assert "STRATEGY_STYLE_UNSUPPORTED" in item["reasons"]


@pytest.mark.parametrize("payload", [
    {"confidence": True}, {"liquidity_score": float("nan")}, {"estimated_cost_bps": -1},
    {"expected_edge_bps": 10**10000},
])
def test_malformed_candidate_values_rejected(payload):
    with pytest.raises(ValueError):
        rank_strategy_candidates(context(), [candidate(**payload)])


def test_score_threshold_can_force_abstention():
    result = rank_strategy_candidates(context(), [candidate()], minimum_score=0.99)
    assert result["decision"] == "NO_TRADE"
    assert "SUITABILITY_SCORE_BELOW_FLOOR" in result["ranked_candidates"][0]["reasons"]


def test_futures_candidates_require_verified_contract_metadata():
    candidate_futures = candidate(style="futures_directional")
    blocked = rank_strategy_candidates(context(asset_class="futures"), [candidate_futures])
    assert blocked["decision"] == "NO_TRADE"
    assert "DERIVATIVE_CONTRACT_METADATA_UNVERIFIED" in blocked["ranked_candidates"][0]["reasons"]

    allowed_for_review = rank_strategy_candidates(
        context(asset_class="futures", contract_metadata_valid=True),
        [candidate_futures],
    )
    assert allowed_for_review["decision"] == "CANDIDATE_FOR_REVIEW"


def test_options_multi_leg_candidates_require_verified_contract_metadata():
    options_candidate = candidate(style="options_multi_leg")
    blocked = rank_strategy_candidates(context(asset_class="options"), [options_candidate])
    assert blocked["decision"] == "NO_TRADE"
    assert "DERIVATIVE_CONTRACT_METADATA_UNVERIFIED" in blocked["ranked_candidates"][0]["reasons"]

    allowed_for_review = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [options_candidate],
    )
    assert allowed_for_review["decision"] == "CANDIDATE_FOR_REVIEW"


def test_options_strategy_cannot_be_ranked_for_cash_equity_context():
    result = rank_strategy_candidates(context(asset_class="equity"), [candidate(style="options_multi_leg")])
    assert result["decision"] == "NO_TRADE"
    assert "OPTIONS_STRATEGY_REQUIRES_OPTIONS_ASSET" in result["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("asset,style", [
    ("futures", "futures_directional"),
    ("options", "options_multi_leg"),
])
@pytest.mark.parametrize("regime", ["trending", "ranging", "volatile"])
def test_derivative_styles_are_ranked_across_supported_regimes(asset, style, regime):
    result = rank_strategy_candidates(
        context(asset_class=asset, regime=regime, contract_metadata_valid=True),
        [candidate(style=style)],
    )
    assert len(result["ranked_candidates"]) == 1
    assert result["ranked_candidates"][0]["style"] == style
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"


def test_derivative_style_mismatch_is_retained_as_no_trade_not_dropped():
    result = rank_strategy_candidates(context(asset_class="equity"), [
        candidate(style="futures_directional"),
        candidate(style="options_multi_leg"),
    ])
    assert [item["style"] for item in result["ranked_candidates"]] == [
        "futures_directional", "options_multi_leg"
    ]
    assert result["decision"] == "NO_TRADE"
    assert all(item["status"] == "NO_TRADE" for item in result["ranked_candidates"])


def test_every_supported_style_is_retained_even_without_regime_fit_entry(monkeypatch):
    from trading_intelligence import strategy_suitability as module

    monkeypatch.setitem(module.STYLE_REGIME_FIT, "options_multi_leg", {})
    result = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate(style="options_multi_leg")],
    )
    assert len(result["ranked_candidates"]) == 1
    assert result["ranked_candidates"][0]["style"] == "options_multi_leg"
    assert result["ranked_candidates"][0]["suitability_score"] == 0.30 * 0.8 + 0.20 * 0.9 + 0.10 * 1.0


@pytest.mark.parametrize("style,asset,extra,reason", [
    ("event_driven", "equity", {}, "EVENT_CONTEXT_SOURCE_UNVERIFIED"),
    ("ipo_event_driven", "equity", {}, "EVENT_CONTEXT_SOURCE_UNVERIFIED"),
    ("cross_venue_arbitrage", "crypto", {}, "ARBITRAGE_QUOTE_EVIDENCE_MISSING"),
    ("funding_arbitrage", "crypto", {}, "ARBITRAGE_QUOTE_EVIDENCE_MISSING"),
])
def test_event_and_arbitrage_styles_fail_closed_without_verified_sources(style, asset, extra, reason):
    result = rank_strategy_candidates(
        context(asset_class=asset),
        [candidate(style=style, **extra)],
    )
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


def test_event_driven_candidate_requires_verified_event_source():
    result = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(style="event_driven", event_source_verified=True)],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


def test_ipo_analysis_is_separate_from_options_and_requires_equity():
    wrong_asset = rank_strategy_candidates(
        context(asset_class="options"),
        [candidate(style="ipo_event_driven", event_source_verified=True)],
    )
    assert wrong_asset["decision"] == "NO_TRADE"
    assert "IPO_ANALYSIS_REQUIRES_EQUITY_ASSET" in wrong_asset["ranked_candidates"][0]["reasons"]


def test_funding_arbitrage_rejects_equity_but_allows_futures_review_gate():
    wrong_asset = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(style="funding_arbitrage")],
    )
    assert wrong_asset["decision"] == "NO_TRADE"
    assert "FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT" in wrong_asset["ranked_candidates"][0]["reasons"]

    # Futures can carry funding mechanics, but missing synchronized executable
    # quote evidence and verified derivative metadata still force abstention.
    futures = rank_strategy_candidates(
        context(asset_class="futures", contract_metadata_valid=True),
        [candidate(style="funding_arbitrage")],
    )
    assert futures["decision"] == "NO_TRADE"
    reasons = futures["ranked_candidates"][0]["reasons"]
    assert "FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT" not in reasons
    assert "ARBITRAGE_QUOTE_EVIDENCE_MISSING" in reasons


def test_calendar_arbitrage_requires_derivative_contract_metadata_and_synchronized_quotes():
    result = rank_strategy_candidates(
        context(asset_class="futures", contract_metadata_valid=True),
        [candidate(style="calendar_arbitrage", synchronized_quotes_valid=True, quote_evidence=[
            {"venue": "NSE", "contract_id": "NIFTY-2027-01", "underlying_id": "NIFTY", "bid": 100, "ask": 101, "bid_size": 10, "ask_size": 10, "fee_bps": 1, "observed_at": datetime.now(timezone.utc).isoformat()},
            {"venue": "NSE", "contract_id": "NIFTY-2027-02", "underlying_id": "NIFTY", "bid": 102, "ask": 103, "bid_size": 10, "ask_size": 10, "fee_bps": 1, "observed_at": datetime.now(timezone.utc).isoformat()},
        ])],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


def test_long_term_investing_is_a_distinct_supported_style():
    result = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(style="long_term_investing")],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["style"] == "long_term_investing"



@pytest.mark.parametrize("style", ["trend_following", "momentum", "breakout", "futures_directional"])
def test_opt_in_multi_timeframe_gate_abstains_without_explicit_confirmation(style):
    asset = "futures" if style == "futures_directional" else "equity"
    ctx = context(
        asset_class=asset,
        contract_metadata_valid=True,
        require_multi_timeframe_confirmation=True,
    )
    result = rank_strategy_candidates(ctx, [candidate(style=style)])
    assert result["decision"] == "NO_TRADE"
    assert "MULTI_TIMEFRAME_CONFIRMATION_MISSING" in result["ranked_candidates"][0]["reasons"]


def test_opt_in_multi_timeframe_gate_accepts_explicit_confirmation_for_review():
    result = rank_strategy_candidates(
        context(require_multi_timeframe_confirmation=True),
        [candidate(style="momentum", multi_timeframe_confirmed=True)],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


def test_multi_timeframe_gate_is_opt_in_for_legacy_candidates():
    result = rank_strategy_candidates(context(), [candidate(style="momentum")])
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


@pytest.mark.parametrize("value", [1, "true", None])
def test_multi_timeframe_policy_requires_a_boolean(value):
    with pytest.raises(ValueError, match="must be boolean"):
        rank_strategy_candidates(
            context(require_multi_timeframe_confirmation=value), [candidate()]
        )


@pytest.mark.parametrize("style", ["swing_trading", "intraday_trading"])
@pytest.mark.parametrize("regime", ["trending", "ranging", "volatile"])
def test_swing_and_intraday_styles_are_registered_across_regimes(style, regime):
    result = rank_strategy_candidates(
        context(regime=regime),
        [candidate(style=style)],
    )
    assert len(result["ranked_candidates"]) == 1
    assert result["ranked_candidates"][0]["style"] == style
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"


@pytest.mark.parametrize("style", ["swing_trading", "intraday_trading"])
def test_swing_and_intraday_can_require_multi_timeframe_confirmation(style):
    result = rank_strategy_candidates(
        context(require_multi_timeframe_confirmation=True),
        [candidate(style=style)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "MULTI_TIMEFRAME_CONFIRMATION_MISSING" in result["ranked_candidates"][0]["reasons"]

    confirmed = rank_strategy_candidates(
        context(require_multi_timeframe_confirmation=True),
        [candidate(style=style, multi_timeframe_confirmed=True)],
    )
    assert confirmed["decision"] == "CANDIDATE_FOR_REVIEW"


def _two_fresh_quotes(*, venue_b="VENUE_B", contract_b="CONTRACT_B", age_b=0):
    from datetime import timedelta
    now = datetime.now(timezone.utc)
    return [
        {"venue": "VENUE_A", "contract_id": "CONTRACT_A", "underlying_id": "BTC-USD", "bid": 99, "ask": 100, "bid_size": 10, "ask_size": 10, "fee_bps": 1, "observed_at": now.isoformat()},
        {"venue": venue_b, "contract_id": contract_b, "underlying_id": "BTC-USD", "bid": 101, "ask": 102, "bid_size": 10, "ask_size": 10, "fee_bps": 1, "observed_at": (now - timedelta(seconds=age_b)).isoformat()},
    ]


def test_arbitrage_boolean_cannot_substitute_for_timestamped_quote_evidence():
    result = rank_strategy_candidates(context(asset_class="crypto"), [candidate(style="cross_venue_arbitrage", synchronized_quotes_valid=True)])
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_QUOTE_EVIDENCE_MISSING" in result["ranked_candidates"][0]["reasons"]


def test_cross_venue_requires_distinct_venues_and_fresh_synchronized_quotes():
    accepted = rank_strategy_candidates(context(asset_class="crypto"), [candidate(style="cross_venue_arbitrage", quote_evidence=_two_fresh_quotes())])
    assert accepted["decision"] == "CANDIDATE_FOR_REVIEW"
    same_venue = rank_strategy_candidates(context(asset_class="crypto"), [candidate(style="cross_venue_arbitrage", quote_evidence=_two_fresh_quotes(venue_b="VENUE_A"))])
    assert "CROSS_VENUE_QUOTES_REQUIRE_DISTINCT_VENUES" in same_venue["ranked_candidates"][0]["reasons"]


def test_arbitrage_quotes_fail_closed_when_stale_or_not_synchronized():
    stale = rank_strategy_candidates(context(asset_class="crypto", max_data_age_seconds=30), [candidate(style="cross_venue_arbitrage", quote_evidence=_two_fresh_quotes(age_b=60))])
    assert "ARBITRAGE_QUOTES_STALE" in stale["ranked_candidates"][0]["reasons"]
    from datetime import timedelta
    now = datetime.now(timezone.utc)
    skewed = _two_fresh_quotes()
    skewed[1]["observed_at"] = (now - timedelta(seconds=8)).isoformat()
    skew = rank_strategy_candidates(context(asset_class="crypto", max_quote_skew_seconds=2), [candidate(style="cross_venue_arbitrage", quote_evidence=skewed)])
    assert "ARBITRAGE_QUOTES_NOT_SYNCHRONIZED" in skew["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("style,asset,reason", [
    ("calendar_arbitrage", "futures", "ARBITRAGE_QUOTES_REQUIRE_DISTINCT_CONTRACTS"),
    ("basis_arbitrage", "futures", "ARBITRAGE_QUOTES_REQUIRE_DISTINCT_CONTRACTS"),
    ("funding_arbitrage", "crypto", "CROSS_VENUE_QUOTES_REQUIRE_DISTINCT_VENUES"),
])
def test_two_leg_arbitrage_requires_distinct_underlying_legs(style, asset, reason):
    result = rank_strategy_candidates(
        context(asset_class=asset, contract_metadata_valid=True),
        [candidate(style=style, quote_evidence=_two_fresh_quotes(venue_b="VENUE_A", contract_b="CONTRACT_A"))],
    )
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


def test_calendar_arbitrage_accepts_distinct_contract_identifiers():
    result = rank_strategy_candidates(
        context(asset_class="futures", contract_metadata_valid=True),
        [candidate(style="calendar_arbitrage", quote_evidence=_two_fresh_quotes(venue_b="NSE", contract_b="CONTRACT_B"))],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"

 
def test_arbitrage_rejects_quotes_for_different_underlyings():
    evidence = _two_fresh_quotes()
    evidence[1]["underlying_id"] = "ETH-USD"
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=evidence)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_QUOTES_REQUIRE_SAME_UNDERLYING" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_requires_explicit_underlying_identity_on_each_leg():
    evidence = _two_fresh_quotes()
    evidence[1].pop("underlying_id")
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=evidence)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_QUOTE_EVIDENCE_INVALID" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_requires_positive_executable_top_of_book_spread():
    # The candidate claims a positive expected edge, but neither direction
    # can buy at one ask and sell at the other bid for a gross spread.
    quotes = _two_fresh_quotes()
    quotes[1]["bid"] = 99.5
    quotes[1]["ask"] = 100.5
    quotes[1]["bids"] = [[99.5, 10]]
    quotes[1]["asks"] = [[100.5, 10]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_accepts_positive_executable_spread_in_either_leg_direction():
    quotes = _two_fresh_quotes()
    quotes[0]["bid"], quotes[0]["ask"] = 103, 104
    quotes[1]["bid"], quotes[1]["ask"] = 99, 100
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes)],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"



def test_arbitrage_requires_explicit_depth_and_fee_evidence():
    quotes = _two_fresh_quotes()
    quotes[0].pop("fee_bps")
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_EXECUTION_COSTS_MISSING" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_rejects_when_fees_and_slippage_erase_net_edge():
    quotes = _two_fresh_quotes()
    quotes[0]["ask"] = 100
    quotes[1]["bid"] = 100.2
    quotes[0]["fee_bps"] = 8
    quotes[1]["fee_bps"] = 8
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes, estimated_slippage_bps=5)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_NET_EDGE_ERASED_BY_COSTS" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_rejects_when_displayed_depth_is_below_requested_quantity():
    quotes = _two_fresh_quotes()
    quotes[0]["ask_size"] = 0.5
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes, desired_quantity=1)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_rank_uses_quote_derived_edge_not_caller_claim_and_does_not_mutate_input():
    supplied = candidate(
        style="cross_venue_arbitrage",
        expected_edge_bps=10_000,
        estimated_cost_bps=0,
        quote_evidence=_two_fresh_quotes(),
    )
    before = dict(supplied)
    result = rank_strategy_candidates(context(asset_class="crypto"), [supplied])
    ranked = result["ranked_candidates"][0]
    # Buy A at 100, sell B at 101: 100 bps gross, less 1+1 bps fees.
    assert ranked["gross_edge_bps"] == pytest.approx(100)
    assert ranked["estimated_cost_bps"] == pytest.approx(2)
    assert ranked["net_edge_bps"] == pytest.approx(98)
    assert supplied == before


def test_rejected_arbitrage_quote_does_not_display_caller_edge_as_validated():
    quotes = _two_fresh_quotes()
    quotes[0]["ask_size"] = 0.5
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="cross_venue_arbitrage",
            expected_edge_bps=9999,
            estimated_cost_bps=0,
            quote_evidence=quotes,
            desired_quantity=1,
        )],
    )
    ranked = result["ranked_candidates"][0]
    assert ranked["status"] == "NO_TRADE"
    assert ranked["gross_edge_bps"] == 0
    assert ranked["estimated_cost_bps"] == 0
    assert ranked["net_edge_bps"] == 0
    assert "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT" in ranked["reasons"]


def test_arbitrage_suitability_score_uses_quote_validated_net_edge():
    # A misleadingly negative caller estimate must not suppress a real,
    # independently evidenced edge in the suitability score.
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="cross_venue_arbitrage",
            expected_edge_bps=-1_000,
            estimated_cost_bps=0,
            quote_evidence=_two_fresh_quotes(),
        )],
    )
    ranked = result["ranked_candidates"][0]
    assert ranked["gross_edge_bps"] == pytest.approx(100)
    assert ranked["net_edge_bps"] == pytest.approx(98)
    # 0.40 regime fit + 0.30 confidence + 0.20 liquidity + 0.10 capped edge.
    assert ranked["suitability_score"] == pytest.approx(0.72)



def test_arbitrage_uses_multi_level_vwap_and_exposes_selected_route():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [[100, 1], [101, 2]]
    quotes[0]["bids"] = [[99, 2], [98, 1]]
    quotes[1]["ask"] = 103
    quotes[1]["bid"] = 102
    quotes[1]["asks"] = [[103, 2], [104, 1]]
    quotes[1]["bids"] = [[102, 1], [101, 2]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", desired_quantity=2, quote_evidence=quotes)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert item["arbitrage_depth_mode"] == "MULTI_LEVEL_VWAP"
    assert item["arbitrage_direction"] == "BUY_VENUE_A_SELL_VENUE_B"
    assert item["arbitrage_gross_edge_bps"] == pytest.approx((101.5 / 100.5 - 1) * 10_000)
    assert item["arbitrage_net_edge_bps"] == pytest.approx(item["arbitrage_gross_edge_bps"] - 2)


def test_arbitrage_depth_costs_can_erase_apparent_top_of_book_cross():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [[100, 1], [105, 1]]
    quotes[0]["bids"] = [[99, 2]]
    quotes[1]["ask"] = 106
    quotes[1]["bid"] = 104
    quotes[1]["asks"] = [[106, 2]]
    quotes[1]["bids"] = [[104, 1], [99, 1]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", desired_quantity=2, quote_evidence=quotes)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_DEPTH_IMPACT_ERASES_GROSS_EDGE" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_depth_incomplete_does_not_fall_back_to_top_of_book():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [[100, 1]]
    quotes[0]["bids"] = [[99, 10]]
    quotes[1]["bid"] = 102
    quotes[1]["ask"] = 103
    quotes[1]["asks"] = [[103, 10]]
    quotes[1]["bids"] = [[102, 10]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", desired_quantity=2, quote_evidence=quotes)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_requires_both_venue_depth_snapshots_when_one_is_supplied():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [[100, 10]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_ORDER_BOOK_DEPTH_INCOMPLETE" in result["ranked_candidates"][0]["reasons"]



def test_arbitrage_rejects_l1_l2_snapshot_mismatch():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [[99.5, 10]]  # L1 says 100: mixed snapshots must abstain.
    quotes[0]["bids"] = [[99, 10]]
    quotes[1]["asks"] = [[103, 10]]
    quotes[1]["bids"] = [[102, 10]]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", desired_quantity=1, quote_evidence=quotes)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert item["status"] == "NO_TRADE"
    assert "ARBITRAGE_TOP_OF_BOOK_DEPTH_MISMATCH" in item["reasons"]
    assert item["net_edge_bps"] == 0


def test_arbitrage_accepts_l1_l2_snapshot_with_matching_best_prices():
    quotes = _two_fresh_quotes()
    quotes[0]["asks"] = [{"price": 100, "size": 2}, {"price": 101, "size": 2}]
    quotes[0]["bids"] = [{"price": 99, "size": 2}]
    quotes[1]["asks"] = [{"price": 102, "size": 2}]
    quotes[1]["bids"] = [{"price": 101, "size": 2}, {"price": 100, "size": 2}]
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", desired_quantity=1, quote_evidence=quotes)],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["arbitrage_depth_mode"] == "MULTI_LEVEL_VWAP"


@pytest.mark.parametrize(
    "evidence,reason",
    [
        ({}, "PAIR_DIAGNOSTICS_UNVERIFIED"),
        ({"pair_diagnostics_valid": True}, "PAIR_CALIBRATION_HOLDOUT_NOT_SEPARATED"),
        (
            {"pair_diagnostics_valid": True, "calibration_holdout_separated": True},
            "PAIR_SURVIVORSHIP_REVIEW_MISSING",
        ),
    ],
)
def test_statistical_arbitrage_requires_explicit_research_validation(evidence, reason):
    result = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(style="statistical_arbitrage", **evidence)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert item["status"] == "NO_TRADE"
    assert reason in item["reasons"]


def test_statistical_arbitrage_is_reviewable_only_after_separate_holdout_and_survivorship_gates():
    result = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(
            style="statistical_arbitrage",
            pair_diagnostics_valid=True,
            calibration_holdout_separated=True,
            survivorship_reviewed=True,
        )],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"


@pytest.mark.parametrize("style", [
    "long_call", "long_put", "short_call", "short_put", "cash_secured_put",
])
def test_single_leg_option_styles_require_options_context_and_verified_legs(style):
    candidate_options = candidate(style=style)
    wrong_asset = rank_strategy_candidates(context(asset_class="equity"), [candidate_options])
    assert wrong_asset["decision"] == "NO_TRADE"
    assert "OPTIONS_STRATEGY_REQUIRES_OPTIONS_ASSET" in wrong_asset["ranked_candidates"][0]["reasons"]

    unverified = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate_options],
    )
    assert unverified["decision"] == "NO_TRADE"
    assert "OPTIONS_LEG_METADATA_UNVERIFIED" in unverified["ranked_candidates"][0]["reasons"]

    verified = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate(
            style=style,
            option_legs_valid=True,
            **({"underlying_coverage_valid": True} if style in {"short_call", "covered_call", "protective_put", "collar"} else {}),
            **({"cash_secured_valid": True} if style in {"short_put", "cash_secured_put"} else {}),
        )],
    )
    assert verified["decision"] == "CANDIDATE_FOR_REVIEW"
    assert verified["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"


@pytest.mark.parametrize(
    "style,evidence,reason",
    [
        ("short_call", {}, "OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED"),
        ("covered_call", {}, "OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED"),
        ("protective_put", {}, "OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED"),
        ("collar", {}, "OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED"),
        ("short_put", {}, "OPTIONS_CASH_COLLATERAL_UNVERIFIED"),
        ("cash_secured_put", {}, "OPTIONS_CASH_COLLATERAL_UNVERIFIED"),
    ],
)
def test_short_option_structures_require_explicit_portfolio_coverage(style, evidence, reason):
    result = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate(style=style, option_legs_valid=True, **evidence)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert item["status"] == "NO_TRADE"
    assert reason in item["reasons"]


@pytest.mark.parametrize(
    "style,evidence",
    [
        ("short_call", {"underlying_coverage_valid": True}),
        ("covered_call", {"underlying_coverage_valid": True}),
        ("protective_put", {"underlying_coverage_valid": True}),
        ("collar", {"underlying_coverage_valid": True}),
        ("short_put", {"cash_secured_valid": True}),
        ("cash_secured_put", {"cash_secured_valid": True}),
    ],
)
def test_option_coverage_evidence_allows_review_not_execution(style, evidence):
    result = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate(style=style, option_legs_valid=True, **evidence)],
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"
    assert "order" in result["limitations"][-1].lower()


def test_funding_arbitrage_rejects_assets_without_funding_mechanism():
    result = rank_strategy_candidates(
        context(asset_class="equity"),
        [candidate(style="funding_arbitrage")],
    )
    assert result["decision"] == "NO_TRADE"
    assert "FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT" in result["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("asset_class,extra_context", [
    ("crypto", {}),
    ("futures", {"contract_metadata_valid": True}),
])
def test_funding_arbitrage_asset_gate_allows_crypto_and_futures(asset_class, extra_context):
    # Both asset classes can carry funding mechanics. Quote evidence and all
    # other arbitrage economics gates still apply independently.
    result = rank_strategy_candidates(
        context(asset_class=asset_class, **extra_context),
        [candidate(style="funding_arbitrage")],
    )
    reasons = result["ranked_candidates"][0]["reasons"]
    assert "FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT" not in reasons
    assert result["decision"] == "NO_TRADE"


def _funding_evidence(quotes, rate_a=2.0, rate_b=5.0, *, age_b=0):
    from datetime import timedelta
    return [
        {
            "venue": quotes[0]["venue"], "contract_id": quotes[0]["contract_id"],
            "rate_bps_per_interval": rate_a, "interval_hours": 8,
            "observed_at": quotes[0]["observed_at"],
        },
        {
            "venue": quotes[1]["venue"], "contract_id": quotes[1]["contract_id"],
            "rate_bps_per_interval": rate_b, "interval_hours": 8,
            "observed_at": (datetime.now(timezone.utc) - timedelta(seconds=age_b)).isoformat(),
        },
    ]


def test_funding_arbitrage_requires_funding_rate_evidence_not_only_cross_venue_quotes():
    quotes = _two_fresh_quotes()
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="funding_arbitrage", quote_evidence=quotes)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert "FUNDING_RATE_EVIDENCE_MISSING" in item["reasons"]
    assert item["net_edge_bps"] == 0


def test_funding_arbitrage_adds_signed_carry_to_quote_edge_and_exposes_it():
    quotes = _two_fresh_quotes()
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="funding_arbitrage", quote_evidence=quotes,
            funding_evidence=_funding_evidence(quotes),
            funding_horizon_intervals=3,
        )],
    )
    item = result["ranked_candidates"][0]
    # Positive funding is paid by longs: long A / short B receives 5 - 2 bps
    # each interval. Three intervals add 9 bps to 100 gross less 2 fees.
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert item["arbitrage_direction"] == "BUY_VENUE_A_SELL_VENUE_B"
    assert item["arbitrage_funding_edge_bps"] == pytest.approx(9)
    assert item["arbitrage_net_edge_bps"] == pytest.approx(107)
    assert item["net_edge_bps"] == pytest.approx(107)


def test_funding_arbitrage_rejects_mismatched_contract_or_stale_rate_observations():
    quotes = _two_fresh_quotes()
    wrong_contract = _funding_evidence(quotes)
    wrong_contract[1]["contract_id"] = "OTHER"
    stale = _funding_evidence(quotes, age_b=120)
    for evidence, expected in (
        (wrong_contract, "FUNDING_RATE_QUOTE_IDENTITY_MISMATCH"),
        (stale, "FUNDING_RATE_EVIDENCE_STALE_OR_UNVERIFIED"),
    ):
        result = rank_strategy_candidates(
            context(asset_class="crypto"),
            [candidate(
                style="funding_arbitrage", quote_evidence=quotes,
                funding_evidence=evidence, funding_horizon_intervals=2,
            )],
        )
        assert result["decision"] == "NO_TRADE"
        assert expected in result["ranked_candidates"][0]["reasons"]


def test_funding_arbitrage_rejects_incomparable_funding_intervals():
    quotes = _two_fresh_quotes()
    evidence = _funding_evidence(quotes)
    evidence[1]["interval_hours"] = 4
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="funding_arbitrage", quote_evidence=quotes,
            funding_evidence=evidence, funding_horizon_intervals=2,
        )],
    )
    assert result["decision"] == "NO_TRADE"
    assert "FUNDING_INTERVALS_NOT_COMPARABLE" in result["ranked_candidates"][0]["reasons"]


def test_funding_arbitrage_can_select_reverse_route_when_signed_carry_changes_ranking():
    quotes = _two_fresh_quotes()
    # The spot cross favours A->B. Depth is supplied for both routes, and
    # positive funding paid by longs at A can make B->A preferable after carry.
    quotes[0]["asks"] = [[100, 2]]
    quotes[0]["bids"] = [[99, 2]]
    quotes[1]["asks"] = [[102, 2]]
    quotes[1]["bids"] = [[101, 2]]
    evidence = _funding_evidence(quotes, rate_a=100, rate_b=0)
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="funding_arbitrage",
            quote_evidence=quotes,
            funding_evidence=evidence,
            funding_horizon_intervals=10,
        )],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert item["arbitrage_direction"] == "BUY_VENUE_B_SELL_VENUE_A"
    assert item["arbitrage_funding_edge_bps"] == pytest.approx(1000)
    assert item["arbitrage_net_edge_bps"] > 0


@pytest.mark.parametrize("horizon", [0, -1, 1.5, 1001, True, float("nan")])
def test_funding_arbitrage_rejects_invalid_or_non_integer_horizon(horizon):
    quotes = _two_fresh_quotes()
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(
            style="funding_arbitrage",
            quote_evidence=quotes,
            funding_evidence=_funding_evidence(quotes),
            funding_horizon_intervals=horizon,
        )],
    )
    assert result["decision"] == "NO_TRADE"
    assert "FUNDING_RATE_EVIDENCE_INVALID" in result["ranked_candidates"][0]["reasons"]


def test_arbitrage_rejects_any_future_quote_timestamp_without_clock_grace():
    future = _two_fresh_quotes()
    future[1]["observed_at"] = (datetime.now(timezone.utc) + timedelta(seconds=1)).isoformat()
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=future)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "ARBITRAGE_QUOTE_FUTURE_TIMESTAMP" in result["ranked_candidates"][0]["reasons"]



def test_finite_inputs_that_overflow_net_edge_fail_closed_without_non_finite_output():
    result = rank_strategy_candidates(
        context(),
        [candidate(expected_edge_bps=-1.7e308, estimated_cost_bps=1.7e308)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert item["status"] == "NO_TRADE"
    assert item["net_edge_bps"] == 0.0
    assert "NET_EDGE_ARITHMETIC_OVERFLOW" in item["reasons"]
    assert all(
        isinstance(value, (int, float)) and __import__("math").isfinite(value)
        for value in (item["gross_edge_bps"], item["estimated_cost_bps"], item["net_edge_bps"], item["suitability_score"])
    )


def test_arbitrage_quote_arithmetic_overflow_abstains():
    quotes = _two_fresh_quotes()
    quotes[0]["ask"] = 1e-308
    quotes[0]["bid"] = 1e-308
    quotes[1]["bid"] = 1e308
    quotes[1]["ask"] = 1e308
    result = rank_strategy_candidates(
        context(asset_class="crypto"),
        [candidate(style="cross_venue_arbitrage", quote_evidence=quotes)],
    )
    item = result["ranked_candidates"][0]
    assert result["decision"] == "NO_TRADE"
    assert item["status"] == "NO_TRADE"
    assert "ARBITRAGE_ARITHMETIC_OVERFLOW" in item["reasons"]
    assert all(
        isinstance(value, (int, float)) and __import__("math").isfinite(value)
        for value in (item["gross_edge_bps"], item["estimated_cost_bps"], item["net_edge_bps"], item["suitability_score"])
    )
