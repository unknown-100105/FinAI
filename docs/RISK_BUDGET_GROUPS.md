# Portfolio exposure-group risk budgeting

The portfolio risk-budget API can derive existing stop risk, gross exposure and
exposure-group balances from an explicit `open_positions` snapshot. Every
existing position must carry an exposure-group label when group caps are
enabled; unknown classifications fail closed.

A candidate may belong to a group that has no current holdings. That is a
known zero existing balance, not missing portfolio data. The API now seeds
such candidate groups at zero **after** validating any caller-supplied
existing-group snapshot against the existing positions. The allocator then
applies the same per-group notional ceiling to the candidate as it does to
groups that already have holdings.

This ordering matters: candidate groups are not added before snapshot
reconciliation, so a caller cannot use a new candidate label to conceal or
rewrite an existing holding's classified exposure.

## Evidence and boundaries

- Regression: `tests/test_risk_budget_new_exposure_group_api.py` verifies a
  new HEALTH group can be sized while an existing TECH holding remains in the
  derived snapshot, and that the new group stays within its configured cap.
- Existing normalization and duplicate-key protections remain in place.
- Group labels are still caller-supplied metadata. They are not an issuer,
  sector or instrument master and are not independently authenticated.
- The endpoint returns paper-sizing candidates only. It does not create orders,
  reserve cash atomically in the paper ledger, validate broker margin or enable
  live execution.
