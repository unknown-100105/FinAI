The walk-forward runner now validates the entire input candle sequence before creating folds. Timestamps must be strings with timezone offsets and must be strictly increasing after UTC normalization; duplicate instants and out-of-order bars are rejected rather than silently sorted. This prevents malformed chronological input from producing apparently valid fold boundaries. Four regressions cover reversed adjacent bars, duplicate timestamps, naive timestamps and missing timestamp values. This is input-integrity validation only: it does not authenticate market data, establish point-in-time universe membership, or solve survivorship/corporate-action bias. Code commit: `cc2fa3d8974ccbc56dcf8e8322d68b7112464894`; tests commit: `7d29387e970f36a03acd95cdd2dd5680b8183a96`. Exact-head CI is required before this change is considered verified.


## Dec 20 — walk-forward benchmark-relative fold diagnostics

Walk-forward folds now expose the raw buy-and-hold **price** return for each exact out-of-sample interval and the strategy's net return minus that raw price return. The summary reports mean and median fold excess return and the percentage of folds with positive excess return. This makes relative fold behavior visible instead of presenting strategy returns without a comparator.

Interpretation limits are deliberate: the comparator is a simple first-open-to-last-close price move. It is not a total-return index and excludes dividends, benchmark transaction costs, taxes, financing and investability constraints. Excess return is therefore a descriptive comparison, not alpha, risk-adjusted performance or proof of an exploitable edge. The fold metrics retain independent capital resets and must not be read as compounded portfolio returns. Data remain caller-supplied and unauthenticated.

Implementation commit: `cbffb579230ac7aba89a375a52b9ec669fff8604`. Regression commit: `b322d4386e655e9bf8215cd711e62fd7f8354ae1`. Exact-head CI is pending until all checks for the final head complete.

Compatibility note: the existing `buy_hold_return_percent` fold field is retained as a backward-compatible alias of `buy_hold_price_return_percent`; new consumers should prefer the explicit price-return name.


## Dec 20 CI repair — deterministic walk-forward benchmark comparator regression

The exact-head push Core Validation and Full Python Regression runs at the prior head exposed one regression in the new benchmark-relative test (the engine and API passed their other tests): the test rebuilt `payload(folds=4)` inside each fold iteration. The fixture generator assigns current timestamps, so each rebuilt payload represented a different candle snapshot; searching those new bars for timestamps returned by the original result raised `StopIteration`. The test now constructs one payload, reuses its immutable bar list for the expected comparator, and recomputes each fold's buy-and-hold price return against the exact input used by the engine. This is a test determinism correction; production calculation behavior is unchanged.

Repair commit: `2d152d87485134b1db8f05fb0b5947c1fd529b49`. The repair has been pushed to the PR branch; exact-head Actions results are pending. Prior-head failures: Core Validation push run [50565503257](https://github.com/unknown-100105/FinAI/actions/runs/50565503257) and PR run [50565505284](https://github.com/unknown-100105/FinAI/actions/runs/50565505284); Full Python Regression push run [50565503297](https://github.com/unknown-100105/FinAI/actions/runs/50565503297) and PR run [50565505228](https://github.com/unknown-100105/FinAI/actions/runs/50565505228). The logs reported this same single failing test (1443 passed in Core; 1997 passed in Full Python) and successful frontend build, RAG keyless and Windows launcher parse jobs. These prior-head runs are not evidence for the repair SHA. No local test run is claimed.


## Dec 20 — historical market-data quality endpoint

Added `GET /api/v1/trading-intelligence/market-data/datasets/{dataset_id}/quality`. It reports stored-checksum integrity, bar count, large timestamp gaps, future timestamps and timeframe-relative staleness. Invalid checksums and materially future-dated final bars block backtest use; stale datasets are labelled stale and gaps degrade the report. A clean user-supplied historical dataset is still labelled `HISTORICAL_RESEARCH_ONLY`.

The endpoint always returns `eligible_for_live_signals: false` and `live_data: false`. Freshness is not source authentication; checksum integrity is not evidence that the source prices, corporate actions, universe membership or venue specifications are correct. The freshness threshold is four timeframe intervals (with a five-minute minimum), a conservative diagnostic rather than a market-session calendar.

Implementation: `6a893b7ec246e093359efddd13d6c084359f5943` and API integration `4f850f06ef4971d19e9f06caec89d53a447dc059`. Unit tests: `6bdc5e0079572f556fe1d454721453e18df25eee`; API tests are added in the current tranche. Exact-head CI is required before marking this integrated path verified.


## Dec 20 — UTC-normalized duplicate-instant regression

Added a regression proving that two differently formatted ISO-8601 timestamps representing the same UTC instant are rejected as duplicate walk-forward observations. The first timestamp uses an explicit +05:30 offset and the next uses UTC; comparing timestamp strings lexically would miss this duplicate, while the engine's UTC normalization correctly rejects it. This strengthens the existing strict chronology gate without changing runtime behavior. Test commit: `8c709fb71ebb48f172513342e5931f304f4b2410`. Exact-head CI for the test commit is pending; no local test execution is claimed.
