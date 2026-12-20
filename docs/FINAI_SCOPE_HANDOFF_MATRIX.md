

## Dec 20 — walk-forward input chronology validation

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward input chronology | Rejects missing/non-string timestamps, timezone-naive timestamps, duplicate instants and out-of-order candles after UTC normalization; input is never silently sorted | Four direct regressions cover reversed adjacent bars, duplicate timestamps, naive timestamps and missing timestamp | Existing walk-forward engine and API; no new dependency or endpoint | Pending on this new head | Validates caller-provided sequence ordering only; does not authenticate prices/timestamps or resolve survivorship/corporate-action bias |

Code: `cc2fa3d8974ccbc56dcf8e8322d68b7112464894`. Tests: `7d29387e970f36a03acd95cdd2dd5680b8183a96`. Contract documentation: `49a7d784fe168e5ff6f65d330b10118de2535bc4`. No local test execution is claimed. The current head must pass exact-head CI before this tranche is marked verified. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 20 — walk-forward benchmark-relative fold diagnostics

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward benchmark-relative diagnostics | Per-fold raw buy-and-hold price return, net strategy excess return, mean/median excess and positive-excess fold rate | Recomputes every fold comparator and all three summary values from the OOS candle intervals | Existing walk-forward engine/API response; no new dependency | Pending for the final commit | Price-only comparator excludes dividends, fees, taxes, financing and investability; not alpha or a total-return benchmark |

Code: `cbffb579230ac7aba89a375a52b9ec669fff8604`. Tests: `b322d4386e655e9bf8215cd711e62fd7f8354ae1`. Contract docs: `bd4204557b9074b50dab555d6b8d7c9384ac6a38`. No local test execution is claimed.
