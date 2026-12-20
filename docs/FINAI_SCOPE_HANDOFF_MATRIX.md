

## Dec 20 — walk-forward input chronology validation

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward input chronology | Rejects missing/non-string timestamps, timezone-naive timestamps, duplicate instants and out-of-order candles after UTC normalization; input is never silently sorted | Four direct regressions cover reversed adjacent bars, duplicate timestamps, naive timestamps and missing timestamp | Existing walk-forward engine and API; no new dependency or endpoint | Pending on this new head | Validates caller-provided sequence ordering only; does not authenticate prices/timestamps or resolve survivorship/corporate-action bias |

Code: `cc2fa3d8974ccbc56dcf8e8322d68b7112464894`. Tests: `7d29387e970f36a03acd95cdd2dd5680b8183a96`. Contract documentation: `49a7d784fe168e5ff6f65d330b10118de2535bc4`. No local test execution is claimed. The current head must pass exact-head CI before this tranche is marked verified. PR #27 remains draft/open/unmerged; `main` untouched.
