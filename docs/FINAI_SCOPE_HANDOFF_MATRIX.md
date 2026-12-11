

## Dec 11 — grouped realized-path attribution reconciliation

- The realized closed-trade attribution primitive now reports per-group realized path drawdown, maximum consecutive net-loss count, ending cumulative realized P&L and explicit `INPUT_SEQUENCE` ordering for symbol, strategy and side groupings.
- The grouping calculation preserves each group's relative input order. Chronological interpretation requires chronologically ordered input trades; the output is not account-equity or portfolio-NAV drawdown, group drawdowns are not additive, and open positions/cash flows/financing remain excluded.
- Implementation and tests are present in `trading_intelligence/attribution.py` and the attribution regression suite; the contract and limitations are documented in `docs/TRADING_INTELLIGENCE.md`.
- **Verification status:** committed. The current exact branch head was not available from the repository search response in this run, and no exact-head CI evidence was independently recovered for this latest grouped-path tranche. Do not mark it CI-verified based on earlier green runs. No local execution or Windows runtime verification is claimed.
- This is descriptive realized accounting, not causal strategy attribution, a risk-limit input, forecast or evidence of trading edge.
