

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
