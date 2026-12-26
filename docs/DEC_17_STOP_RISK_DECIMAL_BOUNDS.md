# Dec 17 — bounded decimal handling for paper stop-risk aggregation

Implemented on `work/finai-completion-research`.

- Reject boolean/null numeric values instead of relying on Python's bool-is-int relationship or accidental string coercion.
- Bound decimal text length, significant precision and magnitude before arithmetic, preventing extreme exponents from causing context-dependent failures.
- Perform stop-risk multiplication/rounding under a private Decimal precision context and convert Decimal arithmetic failures into the domain-level `StopRiskError`.
- Preserve conservative per-position round-up-to-paise semantics and the existing long-only paper-risk contract.

Regression coverage in `tests/test_paper_stop_risk.py` covers bool/null, extreme exponents, overlong representations and a large-but-bounded arithmetic case.

This is input hardening for a paper-ledger estimate only. It does not add short exposure, gap/slippage/FX/borrow/margin treatment, venue metadata authentication or broker execution. Exact-head Actions must pass before this tranche is marked verified; no local test execution is claimed.
