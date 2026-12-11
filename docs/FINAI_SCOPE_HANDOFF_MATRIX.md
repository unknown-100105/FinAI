

## Dec 11 — grouped realized-path attribution reconciliation

- The realized closed-trade attribution primitive now reports per-group realized path drawdown, maximum consecutive net-loss count, ending cumulative realized P&L and explicit `INPUT_SEQUENCE` ordering for symbol, strategy and side groupings.
- The grouping calculation preserves each group's relative input order. Chronological interpretation requires chronologically ordered input trades; the output is not account-equity or portfolio-NAV drawdown, group drawdowns are not additive, and open positions/cash flows/financing remain excluded.
- Implementation and tests are present in `trading_intelligence/attribution.py` and the attribution regression suite; the contract and limitations are documented in `docs/TRADING_INTELLIGENCE.md`.
- **Verification status:** committed. The current exact branch head was not available from the repository search response in this run, and no exact-head CI evidence was independently recovered for this latest grouped-path tranche. Do not mark it CI-verified based on earlier green runs. No local execution or Windows runtime verification is claimed.
- This is descriptive realized accounting, not causal strategy attribution, a risk-limit input, forecast or evidence of trading edge.

## Dec 12 — concurrent paper stop-risk reservation regression

- Added a two-connection SQLite race test proving that two simultaneous BUY requests cannot both consume the same persisted aggregate stop-risk budget.
- Each candidate adds INR 60.10 stop risk after fee-inclusive entry basis; with a INR 100 budget exactly one BUY may commit. The other transaction must roll back, leaving one open protected position and one order.
- This exercises the existing BEGIN IMMEDIATE transaction boundary across independent ledger instances; it does not introduce a process-local lock or claim broker execution safety.
- Commit: 44d7b4107640761747639dc88407210fa6294dbe. Exact-head CI is pending; test is committed but not yet CI-verified.
- Boundaries: paper-only, long-only stop-risk model; no gap/slippage/borrow/margin/FX treatment, authenticated instrument metadata or live broker path.


## Dec 12 — concurrent paper stop-risk reservation exact-head CI

The concurrent BUY regression commit `44d7b4107640761747639dc88407210fa6294dbe` is now verified by GitHub Actions on both push and pull_request events:

- Push Core Validation: [#2254](https://github.com/unknown-100105/FinAI/actions/runs/48859555287) — success.
- Push Full Python Regression: [#2091](https://github.com/unknown-100105/FinAI/actions/runs/48859555922) — success.
- Push Knowledge Substrate: [#1924](https://github.com/unknown-100105/FinAI/actions/runs/48859555275) — success.
- PR Core Validation: [#2255](https://github.com/unknown-100105/FinAI/actions/runs/48859563414) — success.
- PR Full Python Regression: [#2092](https://github.com/unknown-100105/FinAI/actions/runs/48859563477) — success.
- PR Knowledge Substrate: [#1925](https://github.com/unknown-100105/FinAI/actions/runs/48859563415), Research Schema: [#1225](https://github.com/unknown-100105/FinAI/actions/runs/48859563543), Concept Bottleneck: [#916](https://github.com/unknown-100105/FinAI/actions/runs/48859563427), and Agent Skills Validation: [#62](https://github.com/unknown-100105/FinAI/actions/runs/48859563438) — all success.

This verifies the concurrency regression on that exact code commit. It does not establish real broker concurrency safety or Windows interactive runtime verification. The paper ledger remains simulation-only; live brokerage stays disabled.


## Dec 12 — backtest future-data leakage regression

- Added a parameterized prefix-invariance regression for all four implemented OHLC strategy rules (trend following, momentum, mean reversion, breakout).
- The test holds the first 65 bars fixed, radically perturbs only the unseen suffix, and asserts that every trade entry before the boundary retains the same timestamp, side and entry price. This guards against accidental look-ahead in entry decisions; it is not a proof of all backtest correctness or a substitute for independent holdout/robustness work.
- Code/test commit: 7bc82ac1c26e85a498ae084de3850391eae8fc67.
- GitHub Actions push and pull_request workflow lookups initially returned no runs for this exact SHA. Treat this tranche as committed and pending CI, not verified. No local test run or Windows runtime check is claimed.
- Existing boundaries remain: caller-supplied OHLC only; no point-in-time survivorship-safe universe, corporate actions, reliable live feeds, exchange contract/margin/settlement integration, or live broker execution.


## Dec 12 exact-head CI — backtest prefix-invariance regression

The parameterized prefix-invariance test commit `7bc82ac1c26e85a498ae084de3850391eae8fc67` is verified by GitHub Actions on both push and pull_request events:

- Push Core Validation #2261 — success.
- Push Full Python Regression #2098 — success.
- Push Knowledge Substrate #1931 — success.
- PR Core Validation #2262 — success.
- PR Full Python Regression #2099 — success.
- PR Knowledge Substrate #1932, Research Schema #1228, Concept Bottleneck #919, Agent Skills Validation #65 — all success.

This verifies the prefix-invariance regression on the exact code commit. It checks pre-cutoff trade entry timestamp/side/price invariance for the four implemented OHLC strategies when only the unseen suffix changes. It is a targeted leakage regression, not a proof of full backtest correctness, survivorship-bias control, execution realism or robust out-of-sample edge. No local test or Windows runtime execution is claimed.
