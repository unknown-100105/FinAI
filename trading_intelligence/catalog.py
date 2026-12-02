"""Static, evidence-labelled market and strategy coverage for FinAI.

This is a capability registry, not a signal generator. Statuses deliberately
separate implemented code from research candidates and provider-dependent ideas.
"""
from __future__ import annotations

CATALOG_VERSION = "1.0.0"

ASSET_CLASS_CATALOG = [
    {
        "id": "EQUITY",
        "label": "Listed equities",
        "market_types": ["cash_equity"],
        "instrument_types": ["CASH_SHARE", "IPO_NEW_LISTING"],
        "tradable_directly": True,
        "contract_metadata_required": False,
        "additional_metadata": ["exchange", "currency", "trading_calendar", "corporate_actions", "settlement_cycle"],
        "notes": "IPO/new-listing analysis is separate from ordinary secondary-market cash-share trading. Pre-IPO securities are not assumed to be accessible.",
    },
    {
        "id": "ETF",
        "label": "Exchange-traded funds",
        "market_types": ["listed_fund", "index_etf", "commodity_etf"],
        "instrument_types": ["ETF", "INDEX_TRACKING_ETF", "COMMODITY_ETF"],
        "tradable_directly": True,
        "contract_metadata_required": False,
        "additional_metadata": ["exchange", "currency", "expense_ratio", "holdings_or_index", "trading_calendar", "corporate_actions"],
        "notes": "Fund holdings, tracking difference, liquidity and creation/redemption mechanics are not inferred from a ticker.",
    },
    {
        "id": "INDEX",
        "label": "Market indexes and benchmarks",
        "market_types": ["benchmark_index"],
        "instrument_types": ["INDEX_LEVEL", "INDEX_ETF", "INDEX_FUTURE", "INDEX_OPTION"],
        "tradable_directly": False,
        "contract_metadata_required": False,
        "additional_metadata": ["index_provider", "constituent_methodology", "tradable_wrapper"],
        "notes": "An index level is a benchmark, not a directly executable security. Trade a verified ETF, future or option wrapper.",
    },
    {
        "id": "COMMODITY",
        "label": "Commodities",
        "market_types": ["spot_commodity", "commodity_future", "commodity_fund"],
        "instrument_types": ["SPOT_COMMODITY", "COMMODITY_FUTURE", "COMMODITY_ETF"],
        "tradable_directly": False,
        "contract_metadata_required": True,
        "additional_metadata": ["unit", "quality_grade", "delivery_location", "storage_or_carry", "expiry", "roll_calendar"],
        "notes": "Spot accessibility varies by venue; futures and funds have distinct carry, delivery, roll and tracking risks.",
    },
    {
        "id": "FX",
        "label": "Foreign exchange",
        "market_types": ["spot_fx", "fx_forward", "fx_future"],
        "instrument_types": ["CURRENCY_PAIR", "FX_FORWARD", "FX_FUTURE"],
        "tradable_directly": True,
        "contract_metadata_required": True,
        "additional_metadata": ["base_currency", "quote_currency", "pip_value", "conversion_rate", "rollover_or_funding", "settlement"],
        "notes": "Position value and risk must be converted to the account currency; rollover and venue conventions matter.",
    },
    {
        "id": "CRYPTO",
        "label": "Crypto assets",
        "market_types": ["crypto_spot", "crypto_perpetual", "crypto_future"],
        "instrument_types": ["CRYPTO_SPOT", "PERPETUAL_SWAP", "DATED_CRYPTO_FUTURE"],
        "tradable_directly": True,
        "contract_metadata_required": False,
        "additional_metadata": ["venue", "custody_model", "quote_currency", "funding_rate", "mark_and_index_price", "liquidation_rules"],
        "notes": "Venue, custody, stablecoin, funding, liquidation and jurisdiction risks differ; cross-venue prices are not assumed executable.",
    },
    {
        "id": "FUTURES",
        "label": "Listed futures",
        "market_types": ["equity_index_future", "commodity_future", "fx_future", "crypto_future"],
        "instrument_types": ["FUTURES_CONTRACT"],
        "tradable_directly": True,
        "contract_metadata_required": True,
        "additional_metadata": ["contract_multiplier", "tick_size", "tick_value", "expiry", "initial_and_maintenance_margin", "settlement_or_delivery", "roll_calendar"],
        "notes": "The OHLC technical scanner does not size futures. Contract multiplier, margin and expiry-aware accounting are required first.",
    },
    {
        "id": "OPTIONS",
        "label": "Listed options",
        "market_types": ["equity_option", "index_option", "commodity_option", "fx_option", "crypto_option"],
        "instrument_types": ["OPTION_CONTRACT"],
        "tradable_directly": True,
        "contract_metadata_required": True,
        "additional_metadata": ["underlying", "call_or_put", "strike", "expiry", "exercise_style", "multiplier", "implied_volatility", "dividend_or_carry", "margin", "assignment_and_settlement"],
        "notes": "Options Lab is limited to user-input European same-expiry valuation and expiry payoff. It is not an exchange contract master or margin engine.",
    },
]

STRATEGY_CATALOG = [
    {
        "id": "trend_following", "name": "Trend following", "category": "directional",
        "styles": ["POSITION", "SWING", "INTRADAY"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["1h", "4h", "1d", "1w"], "status": "implemented",
        "description": "EMA20/EMA50 alignment with close confirmation in the OHLC scanner/backtester.",
        "prerequisites": ["50+ chronological candles", "fresh timezone-aware OHLCV", "fees and slippage assumptions"],
        "risk_disclosure": "Heuristic trend screen; gaps, regime shifts, corporate actions and short-side losses can exceed the stop scenario.",
    },
    {
        "id": "momentum", "name": "Momentum", "category": "directional",
        "styles": ["POSITION", "SWING", "INTRADAY"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["15m", "1h", "4h", "1d", "1w"], "status": "implemented",
        "description": "20-bar return screen with next-bar-open historical simulation.",
        "prerequisites": ["21+ candles for signal; 50+ for backtest", "fresh OHLCV", "cost assumptions"],
        "risk_disclosure": "Momentum can reverse sharply; the ranking score is not a probability or expected return.",
    },
    {
        "id": "mean_reversion", "name": "Mean reversion", "category": "directional",
        "styles": ["SWING", "INTRADAY"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["5m", "15m", "1h", "4h", "1d"], "status": "implemented",
        "description": "20-close z-score contrarian screen with fixed-rule backtesting.",
        "prerequisites": ["50+ candles", "fresh OHLCV", "stable instrument definition"],
        "risk_disclosure": "A persistent trend can keep prices away from the historical mean; no stationarity or cointegration test is implied.",
    },
    {
        "id": "breakout", "name": "Breakout", "category": "directional",
        "styles": ["SWING", "INTRADAY"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["5m", "15m", "1h", "4h", "1d"], "status": "implemented",
        "description": "Close outside the preceding 20-candle high/low range.",
        "prerequisites": ["21+ candles", "fresh OHLCV", "cost and gap-risk assumptions"],
        "risk_disclosure": "False breakouts, opening gaps and intrabar ordering ambiguity can materially change outcomes.",
    },
    {
        "id": "swing_trading", "name": "Swing trading", "category": "time_horizon",
        "styles": ["SWING"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["4h", "1d", "1w"], "status": "implemented_limited",
        "description": "Uses the existing trend, momentum, mean-reversion and breakout rules on swing-length candles; no separate swing optimizer.",
        "prerequisites": ["timestamped 4h/daily/weekly OHLCV", "overnight-gap and financing assumptions"],
        "risk_disclosure": "Overnight gaps, borrow, financing, dividends and corporate actions are not fully modeled.",
    },
    {
        "id": "intraday_trading", "name": "Intraday trading", "category": "time_horizon",
        "styles": ["INTRADAY"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO"],
        "horizons": ["1m", "5m", "15m", "1h"], "status": "implemented_limited",
        "description": "Existing OHLC rules accept intraday bars, but do not enforce exchange sessions or auction windows.",
        "prerequisites": ["session-aligned candles", "venue calendar", "intraday fees and realistic slippage"],
        "risk_disclosure": "No order-book, queue-position, latency or market-impact simulation is provided.",
    },
    {
        "id": "long_term_investing", "name": "Long-term investing", "category": "portfolio",
        "styles": ["LONG_TERM", "POSITION"], "asset_classes": ["EQUITY", "ETF"],
        "horizons": ["1w", "1mo"], "status": "research_only",
        "description": "Portfolio and valuation research candidate; no fundamental/security-selection model is enabled by this registry.",
        "prerequisites": ["point-in-time fundamentals", "corporate actions", "benchmark and suitability constraints"],
        "risk_disclosure": "Historical price screens are not fundamental analysis or a personalized suitability assessment.",
    },
    {
        "id": "pairs_statistical_arbitrage", "name": "Pairs / statistical arbitrage", "category": "relative_value",
        "styles": ["PAIRS", "STATISTICAL_ARBITRAGE"], "asset_classes": ["EQUITY", "ETF", "FX", "CRYPTO"],
        "horizons": ["15m", "1h", "4h", "1d"], "status": "research_only",
        "description": "No paired signal is emitted yet; requires pair selection, cointegration diagnostics and out-of-sample hedge stability.",
        "prerequisites": ["synchronized paired history", "point-in-time pair universe", "hedge-ratio and stationarity tests", "borrow/venue costs"],
        "risk_disclosure": "Correlation is not cointegration; structural breaks and legging risk can remove apparent spreads.",
    },
    {
        "id": "cross_exchange_arbitrage", "name": "Cross-exchange / cross-market arbitrage", "category": "arbitrage",
        "styles": ["CROSS_EXCHANGE"], "asset_classes": ["EQUITY", "ETF", "FX", "CRYPTO"],
        "horizons": ["REAL_TIME"], "status": "provider_required",
        "description": "Monitor only after synchronized executable venue feeds and settlement-aware costs are configured; no live monitor is claimed.",
        "prerequisites": ["timestamp-synchronized bid/ask feeds", "venue balances and transfer constraints", "fees, latency and settlement"],
        "risk_disclosure": "Displayed price differences are not arbitrage unless both legs are executable after fees, latency, funding and venue risk.",
    },
    {
        "id": "basis_calendar_funding", "name": "Calendar / basis / funding arbitrage", "category": "arbitrage",
        "styles": ["CALENDAR", "BASIS", "FUNDING"], "asset_classes": ["COMMODITY", "FX", "CRYPTO", "FUTURES"],
        "horizons": ["INTRADAY", "MULTI_DAY"], "status": "provider_required",
        "description": "Deferred until contract calendars, curves, funding and expiry/roll metadata are available.",
        "prerequisites": ["synchronized spot and derivative curves", "contract specifications", "funding/borrow/carry", "expiry and settlement calendar"],
        "risk_disclosure": "Basis can widen; funding changes, delivery, margin and roll costs can overwhelm convergence.",
    },
    {
        "id": "market_neutral", "name": "Market-neutral / factor-neutral", "category": "relative_value",
        "styles": ["MARKET_NEUTRAL"], "asset_classes": ["EQUITY", "ETF", "FX", "CRYPTO"],
        "horizons": ["1d", "1w"], "status": "research_only",
        "description": "No portfolio-neutral optimizer is enabled; requires factor exposures, hedge instruments and constraints.",
        "prerequisites": ["factor model", "borrow availability", "hedge ratios", "portfolio and liquidity constraints"],
        "risk_disclosure": "Estimated neutrality can fail during correlation breakdowns and liquidity stress.",
    },
    {
        "id": "hedging", "name": "Portfolio hedging", "category": "risk_management",
        "styles": ["HEDGING"], "asset_classes": ["EQUITY", "ETF", "INDEX", "COMMODITY", "FX", "CRYPTO", "FUTURES", "OPTIONS"],
        "horizons": ["INTRADAY", "MULTI_DAY", "LONG_TERM"], "status": "research_only",
        "description": "Stress and exposure diagnostics exist, but no hedge-ratio optimizer or hedge execution workflow is enabled.",
        "prerequisites": ["portfolio exposures", "hedge-instrument mapping", "basis and transaction-cost assumptions"],
        "risk_disclosure": "A hedge can introduce basis, roll, liquidity, margin and model risk; stress offsets are not guaranteed.",
    },
    {
        "id": "event_driven", "name": "Event-driven", "category": "event",
        "styles": ["EVENT_DRIVEN"], "asset_classes": ["EQUITY", "ETF", "FX", "COMMODITY", "CRYPTO"],
        "horizons": ["EVENT_WINDOW"], "status": "provider_required",
        "description": "No news or event signals are emitted without a source-verified, timestamped event feed.",
        "prerequisites": ["licensed/verified event source", "publication and ingestion timestamps", "event taxonomy and impact validation"],
        "risk_disclosure": "Unverified headlines, stale timestamps and post-event leakage can create false signals.",
    },
    {
        "id": "ipo_new_listing", "name": "IPO / new-listing analysis", "category": "primary_market",
        "styles": ["IPO_NEW_LISTING"], "asset_classes": ["EQUITY"],
        "horizons": ["LISTING_WINDOW"], "status": "provider_required",
        "description": "Research-only until authoritative issue, allocation, prospectus, lock-up and listing data sources are configured.",
        "prerequisites": ["official prospectus and exchange notices", "issue/allocation calendar", "lock-up and corporate-action data"],
        "risk_disclosure": "IPO allocation, price bands, lock-ups, limited history and opening volatility differ from seasoned equities.",
    },
    {
        "id": "scalping", "name": "Scalping", "category": "microstructure",
        "styles": ["SCALPING"], "asset_classes": ["EQUITY", "ETF", "FX", "CRYPTO", "FUTURES"],
        "horizons": ["SUB_MINUTE", "1m"], "status": "research_only",
        "description": "Research/simulation only. No scalping execution or order-book strategy is enabled.",
        "prerequisites": ["level-2/order-book data", "queue and latency model", "venue-specific fee schedule", "market-impact validation"],
        "risk_disclosure": "Small gross edges are highly sensitive to fees, spread, queue priority, latency and adverse selection.",
    },
    {
        "id": "options_multileg", "name": "Options multi-leg strategies", "category": "derivatives",
        "styles": ["OPTIONS_MULTI_LEG", "HEDGING"], "asset_classes": ["OPTIONS"],
        "horizons": ["SAME_EXPIRY"], "status": "implemented_limited",
        "description": "Options Lab supports user-input European same-expiry legs, BSM theoretical values/Greeks and expiry payoff for recognized spreads and combinations.",
        "prerequisites": ["underlying spot", "strike, expiry, exercise style and multiplier", "user-supplied IV and rates", "margin/assignment/settlement verification outside FinAI"],
        "risk_disclosure": "No live IV surface, American exercise, early assignment, margin, tax, lot-size or exchange settlement model.",
    },
    {
        "id": "options_calendar_diagonal", "name": "Options calendar / diagonal spreads", "category": "derivatives",
        "styles": ["OPTIONS_MULTI_LEG"], "asset_classes": ["OPTIONS"],
        "horizons": ["MULTI_EXPIRY"], "status": "deferred",
        "description": "Not priced because separate-expiry term structures, volatility surfaces and roll/assignment effects are not modeled.",
        "prerequisites": ["per-expiry volatility surface", "exercise and assignment rules", "term structure and margin model"],
        "risk_disclosure": "Calendar/diagonal payoff is path- and volatility-surface-dependent; a single expiry payoff diagram is insufficient.",
    },
    {
        "id": "futures_directional", "name": "Directional futures", "category": "derivatives",
        "styles": ["TREND", "MOMENTUM", "BREAKOUT", "HEDGING"], "asset_classes": ["FUTURES"],
        "horizons": ["INTRADAY", "MULTI_DAY"], "status": "provider_required",
        "description": "The OHLC scanner abstains on futures until contract multiplier, margin, expiry and settlement inputs are validated.",
        "prerequisites": ["contract master", "multiplier and tick value", "margin schedule", "expiry/roll/settlement rules"],
        "risk_disclosure": "Leverage, margin calls, expiry, delivery and gap risk are not represented by cash-equity sizing.",
    },
]

TRADING_STYLE_CATALOG = [
    {"id": "LONG_TERM", "label": "Long-term / investing", "status": "research_only", "strategy_ids": ["long_term_investing"]},
    {"id": "POSITION", "label": "Position trading", "status": "implemented_limited", "strategy_ids": ["trend_following", "momentum"]},
    {"id": "SWING", "label": "Swing trading", "status": "implemented_limited", "strategy_ids": ["swing_trading", "trend_following", "momentum", "mean_reversion", "breakout"]},
    {"id": "INTRADAY", "label": "Intraday trading", "status": "implemented_limited", "strategy_ids": ["intraday_trading", "trend_following", "momentum", "mean_reversion", "breakout"]},
    {"id": "SCALPING", "label": "Scalping", "status": "research_only", "strategy_ids": ["scalping"]},
    {"id": "PAIRS", "label": "Pairs / statistical arbitrage", "status": "research_only", "strategy_ids": ["pairs_statistical_arbitrage"]},
    {"id": "CROSS_EXCHANGE", "label": "Cross-exchange / cross-market arbitrage", "status": "provider_required", "strategy_ids": ["cross_exchange_arbitrage"]},
    {"id": "CALENDAR", "label": "Calendar / basis / funding arbitrage", "status": "provider_required", "strategy_ids": ["basis_calendar_funding"]},
    {"id": "MARKET_NEUTRAL", "label": "Market-neutral", "status": "research_only", "strategy_ids": ["market_neutral"]},
    {"id": "HEDGING", "label": "Hedging", "status": "research_only", "strategy_ids": ["hedging", "options_multileg"]},
    {"id": "EVENT_DRIVEN", "label": "Event-driven", "status": "provider_required", "strategy_ids": ["event_driven"]},
    {"id": "IPO_NEW_LISTING", "label": "IPO / new listings", "status": "provider_required", "strategy_ids": ["ipo_new_listing"]},
    {"id": "OPTIONS_MULTI_LEG", "label": "Options multi-leg", "status": "implemented_limited", "strategy_ids": ["options_multileg", "options_calendar_diagonal"]},
]

STATUS_DEFINITIONS = {
    "implemented": "A deterministic code path and API/UI integration exist; this does not mean the strategy is profitable or validated.",
    "implemented_limited": "Only the explicitly described subset is implemented; missing contract, session, cost or execution controls remain.",
    "research_only": "A research candidate or diagnostic only; no production signal or live execution is available.",
    "provider_required": "Cannot operate honestly until named external data/metadata providers are configured and validated.",
    "deferred": "Not implemented because required models or contract semantics are absent.",
}

def build_catalog() -> dict:
    """Return a fresh JSON-serializable catalogue for the API."""
    return {
        "catalog_version": CATALOG_VERSION,
        "market_taxonomy": ASSET_CLASS_CATALOG,
        "trading_styles": TRADING_STYLE_CATALOG,
        "strategies": STRATEGY_CATALOG,
        "status_definitions": STATUS_DEFINITIONS,
        "unresolved_terms": {
            "EPO": "Undefined in the project context. Do not treat it as a proprietary instrument acronym; equity, IPO/new listing and options are separate categories until a definition is supplied."
        },
        "execution_policy": {
            "live_brokerage_enabled": False,
            "scalping_live_execution_enabled": False,
            "arbitrage_realtime_enabled": False,
            "market_data_live": False,
            "data_policy": "Only caller-supplied or explicitly labelled synthetic fixtures are used by the keyless Trading Intelligence path."
        },
        "disclaimer": "Registry status describes software coverage, not suitability, expected return or a recommendation. Validate instrument metadata, market rules, liquidity, costs, taxes, margin and jurisdiction before use."
    }
