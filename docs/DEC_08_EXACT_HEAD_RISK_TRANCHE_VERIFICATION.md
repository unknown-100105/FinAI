# Dec 8 exact-head risk tranche verification

**Checked:** 2026-12-08  
**Branch:** `work/finai-completion-research`  
**Implementation head checked:** `ead206d790a3eab9b5dadd5e2095cba39908aff8`  
**PR:** [#27](https://github.com/unknown-100105/FinAI/pull/27), draft/open/unmerged; base `main`  
**Issue:** [#26](https://github.com/unknown-100105/FinAI/issues/26)

## Exact-head CI evidence

All five PR-event workflow families completed successfully on the exact implementation head:

| Workflow | PR run | Result |
|---|---:|---|
| Core Validation | [#1781](https://github.com/unknown-100105/FinAI/actions/runs/48021044911) | success |
| Full Python Regression | [#1618](https://github.com/unknown-100105/FinAI/actions/runs/48021044934) | success |
| Knowledge Substrate Research | [#1451](https://github.com/unknown-100105/FinAI/actions/runs/48021044686) | success |
| Research Schema Checks | [#1013](https://github.com/unknown-100105/FinAI/actions/runs/48021044758) | success |
| Concept Bottleneck Research | [#704](https://github.com/unknown-100105/FinAI/actions/runs/48021044762) | success |

Push-event Core, Full Python Regression and Knowledge Substrate runs also passed on this SHA: [Core #1780](https://github.com/unknown-100105/FinAI/actions/runs/48021033565), [Full #1617](https://github.com/unknown-100105/FinAI/actions/runs/48021033525), [Knowledge #1450](https://github.com/unknown-100105/FinAI/actions/runs/48021033548).

These are GitHub-hosted CI results. They are not a Windows 11 interactive runtime test, live-market validation, broker test, or production-readiness certification.

## Verified behavior represented by this head

- Risk allocator validates one candidate per normalized symbol and rejects malformed numeric/boolean inputs.
- Stop-risk sizing supports LONG/SHORT direction, caller-supplied multiplier, quantity step and optional tick alignment.
- Optional shared caps cover new notional, total gross exposure, named exposure groups and caller-supplied initial margin. Opposing LONG/SHORT candidates consume gross group capacity; they are not netted as assumed hedges.
- Candidate freshness can be made strict with `require_freshness_metadata`; timestamps are checked for timezone awareness, age and excessive future skew. Without that opt-in, legacy `VALID` remains a caller assertion, not authenticated feed provenance.
- Paper-ledger risk preview can derive existing stop-risk and declared group exposure from supplied open-position snapshots, and abstains when stop risk is incomplete.

## Important boundaries still open

1. Caller-supplied exposure-group labels and snapshots are not an authenticated issuer/sector taxonomy.
2. Caller-supplied margin/multiplier/tick/lot metadata is not exchange contract-master or broker margin validation.
3. Risk preview is not an atomic reservation and is not universally coupled to every paper order workflow; concurrent capacity reservation and complete order-path enforcement remain integration work.
4. Correlation matrices and stress links are caller assumptions unless derived from point-in-time, timestamped market observations; no calibrated holdings-weighted covariance risk engine is claimed.
5. Live feeds, real-time arbitrage, event/news providers, brokerage execution, hosted inference capacity, external credentials, and clean Windows runtime verification remain external or incomplete.
6. The 32-category AI taxonomy remains a reference catalog. Do not claim every category is implemented or benchmarked. `stair` and `STAI` remain preserved literal terms; paper-specific STAIR research is distinct and not a resolution of the user's broader wording. `EPO` remains unresolved.

## Safety and release status

Live brokerage execution remains disabled. No live orders, paid accounts, paid infrastructure or billing were used. Keep PR #27 draft/open/unmerged and keep `main` untouched. Do not describe this tranche or the application as production-ready.
