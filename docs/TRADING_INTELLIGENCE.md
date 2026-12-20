The walk-forward runner now validates the entire input candle sequence before creating folds. Timestamps must be strings with timezone offsets and must be strictly increasing after UTC normalization; duplicate instants and out-of-order bars are rejected rather than silently sorted. This prevents malformed chronological input from producing apparently valid fold boundaries. Four regressions cover reversed adjacent bars, duplicate timestamps, naive timestamps and missing timestamp values. This is input-integrity validation only: it does not authenticate market data, establish point-in-time universe membership, or solve survivorship/corporate-action bias. Code commit: `cc2fa3d8974ccbc56dcf8e8322d68b7112464894`; tests commit: `7d29387e970f36a03acd95cdd2dd5680b8183a96`. Exact-head CI is required before this change is considered verified.


## Dec 20 — walk-forward benchmark-relative fold diagnostics

Walk-forward folds now expose the raw buy-and-hold **price** return for each exact out-of-sample interval and the strategy's net return minus that raw price return. The summary reports mean and median fold excess return and the percentage of folds with positive excess return. This makes relative fold behavior visible instead of presenting strategy returns without a comparator.

Interpretation limits are deliberate: the comparator is a simple first-open-to-last-close price move. It is not a total-return index and excludes dividends, benchmark transaction costs, taxes, financing and investability constraints. Excess return is therefore a descriptive comparison, not alpha, risk-adjusted performance or proof of an exploitable edge. The fold metrics retain independent capital resets and must not be read as compounded portfolio returns. Data remain caller-supplied and unauthenticated.

Implementation commit: `cbffb579230ac7aba89a375a52b9ec669fff8604`. Regression commit: `b322d4386e655e9bf8215cd711e62fd7f8354ae1`. Exact-head CI is pending until all checks for the final head complete.

Compatibility note: the existing `buy_hold_return_percent` fold field is retained as a backward-compatible alias of `buy_hold_price_return_percent`; new consumers should prefer the explicit price-return name.
