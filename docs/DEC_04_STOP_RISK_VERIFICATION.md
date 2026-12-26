# 4 December 2026 — paper stop-risk enforcement verification

**Inspected branch head:** `9286f512732cb4ba16b8fc57608a2d3d0119c6a0`  
**PR:** [#27](https://github.com/unknown-100105/FinAI/pull/27), draft/open/unmerged  
**Issue:** [#26](https://github.com/unknown-100105/FinAI/issues/26)  
**Base:** `main` remains untouched.

## Exact-head CI evidence

All five applicable workflow families completed successfully on the inspected exact head:

| Event | Workflow | Run | Result |
|---|---|---:|---|
| push | Core Validation | [1281](https://github.com/unknown-100105/FinAI/actions/runs/47266955297) | success |
| push | Full Python Regression | [1121](https://github.com/unknown-100105/FinAI/actions/runs/47266955276) | success |
| push | Knowledge Substrate Research | [952](https://github.com/unknown-100105/FinAI/actions/runs/47266955235) | success |
| pull_request | Core Validation | [1282](https://github.com/unknown-100105/FinAI/actions/runs/47266964122) | success |
| pull_request | Full Python Regression | [1122](https://github.com/unknown-100105/FinAI/actions/runs/47266963959) | success |
| pull_request | Knowledge Substrate Research | [953](https://github.com/unknown-100105/FinAI/actions/runs/47266964012) | success |
| pull_request | Research Schema Checks | [778](https://github.com/unknown-100105/FinAI/actions/runs/47266964010) | success |
| pull_request | Concept Bottleneck Research | [469](https://github.com/unknown-100105/FinAI/actions/runs/47266963947) | success |

This is repository CI evidence, not independent Windows-runtime or live-market verification.

## Confirmed paper-ledger risk boundary

Inspection of `paper_trading/ledger.py` confirms that a paper BUY and its aggregate stop-risk check execute in the same SQLite write transaction (`BEGIN IMMEDIATE` in the order path). The order path reads all open positions, persisted stops and stored multipliers after applying the proposed fill; incomplete stop coverage or projected risk above the configured INR budget raises `LedgerError` before the order row is committed. The transaction rolls back the account cash, position and stop mutations on failure.

The stop lifecycle is also budget-aware:
- Widening a known stop beyond the aggregate budget is rejected.
- Clearing a stop while the budget is enabled is rejected.
- Tightening is allowed as a risk-reducing repair.
- Legacy unprotected positions can be protected incrementally, but BUY entry remains blocked until all open positions have known stop risk.
- Increasing a stored user-supplied multiplier is rejected when it would breach the budget or when another open position has unknown stop risk.

Regression files: `tests/test_paper_stop_risk_budget.py` and `tests/test_paper_stop_risk_budget_api.py`.

## Important limitations (not promoted to complete)

- Stops are paper-ledger metadata, not exchange/broker stop orders; gaps, slippage, taxes, margin, FX and failed stop execution are not modeled.
- Positions are currently long-only in this stop-risk lifecycle. Multiplier is user-supplied, not checked against exchange contract masters; tick sizes and lot steps are not enforced.
- The aggregate stop-risk budget is not a correlated-risk model and does not replace sector/issuer/market/venue exposure controls.
- A timestamp/age check does not authenticate feed provenance. No live market feed or broker adapter is enabled.
- Windows launcher parsing/build CI is not a clean Windows 11 runtime smoke test.

Keep PR #27 draft and unmerged. Do not modify `main`, enable live brokerage execution, create paid resources, or infer hosted AI capacity. The 32-family AI taxonomy remains a reference catalog; literal `stair` and `STAI` remain preserved/unresolved, and `EPO` remains unresolved.
