# Dec 8, 2026 — exact-head recovery and CI evidence

**Repository:** `unknown-100105/FinAI`  
**Branch:** `work/finai-completion-research`  
**PR:** [#27](https://github.com/unknown-100105/FinAI/pull/27), draft/open/unmerged, base `main`  
**Recovered implementation head:** `bb19e4ec25a4ea30d2c9b20ead360db833346d76`  
**Verification scope:** GitHub Actions triggered by `pull_request` for that exact SHA.

## Exact-head CI

All five returned PR-event workflow runs completed successfully for the recovered SHA:

| Workflow | Run | Result |
|---|---:|---|
| Core Validation | [47986604121](https://github.com/unknown-100105/FinAI/actions/runs/47986604121) | Success |
| Full Python Regression | [47986604189](https://github.com/unknown-100105/FinAI/actions/runs/47986604189) | Success |
| Knowledge Substrate Research | [47986604102](https://github.com/unknown-100105/FinAI/actions/runs/47986604102) | Success |
| Research Schema Checks | [47986604100](https://github.com/unknown-100105/FinAI/actions/runs/47986604100) | Success |
| Concept Bottleneck Research | [47986604245](https://github.com/unknown-100105/FinAI/actions/runs/47986604245) | Success |

These results establish that the repository's configured automated workflows passed on the recovered code head. They do not establish live-feed correctness, hosted inference availability, brokerage safety, external-provider behavior, or a clean Windows 11 runtime. No local test run was performed during this recovery.

## Recovered risk-control implementation

The current branch contains a deterministic candidate risk allocator and a paper risk-preview endpoint. The implementation includes:

- Existing open stop-risk as a required input to the standalone allocator; the paper preview derives it from persisted ledger stops and rejects incomplete snapshots.
- Long/short stop-side validation, caller-supplied multipliers, quantity steps and optional tick alignment.
- Shared stop-risk, per-position notional, aggregate new-notional, optional total gross-exposure, caller-defined group-exposure and optional margin budgets.
- Optional strict freshness-metadata requirement and timestamp age checks. These checks do not authenticate feed identity, exchange sequence or provenance.
- Fail-closed abstention for stale/missing/unavailable data, future timestamps, excessive spread, low confidence, non-positive net edge, exhausted budgets, drawdown and kill switch.
- Paper BUY risk enforcement and persisted protective-stop controls elsewhere in the branch; the risk preview itself remains a preview and does not reserve future capacity.

## Important limitations retained

1. Issuer/sector labels and external exposure snapshots supplied to research APIs are not authoritative instrument-master classifications.
2. The paper preview still rejects duplicate issuer candidates when issuer limits are enabled rather than jointly ranking them under one issuer allowance. It is not an atomic reservation for subsequent orders.
3. Correlation-aware exposure is not universally enforced across every strategy/order path. A PSD-valid caller matrix is not a holdings-weighted authenticated covariance service.
4. Caller-supplied multipliers, tick/lot sizes and margin estimates are not validated against exchange contract masters, span/portfolio margin, collateral haircuts, expiry, assignment or settlement rules.
5. Feed timestamps and status values do not prove provider authenticity or point-in-time market-data integrity.
6. Backtests, pairs discovery, options scenarios and arbitrage research remain constrained by supplied/synthetic data and documented assumptions. Real-time synchronized feeds, funding/borrow, microstructure and trustworthy point-in-time universes remain external.
7. Hosted model inference, multi-provider capacity/failover, real provider credentials, live broker integration and Windows 11 runtime smoke testing remain unverified or unavailable.
8. The 32 model/intelligence categories remain a reference taxonomy, not an implementation checklist. No benchmark, model accuracy, resource or latency claim is made without a recorded measurement.
9. Preserve the literal terms `stair` and `STAI` unresolved; `EPO` is also unresolved. Equity, IPO and options remain separate scopes.

## Handoff interpretation

Status is separated into implemented, automated-tested, integrated and runtime-verified. The successful exact-head CI supports automated verification of configured repository checks only. It must not be described as production readiness or as proof of live-market profitability.

Keep PR #27 draft and unmerged. Keep `main` untouched. No live orders, paid accounts, paid infrastructure or billing were used or authorized.
