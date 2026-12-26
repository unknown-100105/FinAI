# FinAI delivery checkpoint — 6 December 2026

This checkpoint records evidence from the existing GitHub branch and Actions runs. It does not assert that the full product is production-ready.

## Verified CI evidence (exact SHA)

Commit: `d409d0d7df9d5ea7991844f0941408b92f3f99b2`

| Workflow | Event | Run | Result |
|---|---|---:|---|
| Core Validation | push | [47536197647](https://github.com/unknown-100105/FinAI/actions/runs/47536197647) | success |
| Full Python Regression | push | [47536197752](https://github.com/unknown-100105/FinAI/actions/runs/47536197752) | success |
| Knowledge Substrate Research | push | [47536197664](https://github.com/unknown-100105/FinAI/actions/runs/47536197664) | success |
| Core Validation | pull_request | [47536203248](https://github.com/unknown-100105/FinAI/actions/runs/47536203248) | success |
| Full Python Regression | pull_request | [47536203219](https://github.com/unknown-100105/FinAI/actions/runs/47536203219) | success |
| Knowledge Substrate Research | pull_request | [47536203240](https://github.com/unknown-100105/FinAI/actions/runs/47536203240) | success |
| Research Schema Checks | pull_request | [47536203215](https://github.com/unknown-100105/FinAI/actions/runs/47536203215) | success |
| Concept Bottleneck Research | pull_request | [47536203236](https://github.com/unknown-100105/FinAI/actions/runs/47536203236) | success |

These results apply only to the listed SHA. They do not transfer to later commits. The combined commit-status endpoint returned no legacy statuses; Actions workflow runs above are the evidence.

## Risk-allocation tranche represented by that verified SHA

The Dec 5 work at/preceding this verified checkpoint includes deterministic stop-risk preview, explicit `HALTED` / `READY` / `NO_TRADE` decision summaries, aggregate new-notional limits, candidate-level risk/notional ceilings, freshness/confidence/net-edge/spread abstention and persisted paper protective-stop budget controls.

Important boundaries:
- A per-request new-notional cap is not holdings-wide exposure aggregation.
- Candidate confidence/data status is not authenticated market-data provenance.
- Caller-provided contract multipliers are not venue-verified contract specifications.
- Tick alignment when supplied is not a complete exchange lot/tick/margin/settlement rules engine.
- Paper stops are not broker orders and no live execution is enabled.

## Historical failed CI must remain visible

The historical SHA `c13f01858ba9d5a9fe8390f57978bbc9949014ca` had Core Validation #1373 and Full Python Regression #1213 fail in risk-budget tests. The diagnosed issue was handling of optional candidate `max_position_percent=None` in Pydantic-dumped payloads. Do not erase this history or attribute the later green runs to that SHA. The later green evidence is for `d409d0d...` only.

## Completion status and remaining gates

| Area | Implemented | Tested | Integrated | Verified / outstanding |
|---|---|---|---|---|
| Deterministic risk allocation and paper stop-budget controls | Yes, bounded scope | Regression coverage in CI | API + SQLite paper ledger paths | Exact SHA above CI-green; not a broker risk engine |
| Local/keyless finance and RAG foundations | Existing foundation | CI families above | Existing app paths | External/provider-dependent behavior not established |
| Strategy research, OHLC backtests, pairs and options analysis | Existing research paths | Existing tests/CI | Partial workspaces/APIs | No trusted live data or complete execution-cost model |
| Real-time market feeds and arbitrage | No trusted provider evidence | No live-feed test | No | Outstanding |
| Holdings-wide correlation/sector/issuer exposure and atomic allocation-to-order transaction | Partial adjacent controls only | Partial | Not unified | Outstanding |
| Robust holdout, parameter stability and full performance attribution | Partial research methods | Incomplete | Partial | Outstanding |
| Exchange contract specs, lot/tick/margin, taxes, borrow, funding, settlement and venue microstructure | Partial inputs only | Incomplete | No unified source | Outstanding |
| Hosted specialist inference with failover/capacity | Architecture/specification only | Fixtures do not prove hosted availability | Partial/optional | No platform-operated capacity or permanent-free guarantee |
| Windows 11 interactive runtime smoke test | Launcher/CI checks exist | Parse/build checks | Not user-runtime verified | Outstanding |
| Full model/technology decision explorer | Catalog and decision documents | Schema/document checks | Partial | UI/evidence coverage outstanding |

## Taxonomy and ambiguity safeguards

The 32 supplied AI/model categories remain a reference catalog, not an instruction to install or execute all model families. Choose a minimal justified set and record alternatives, measured evidence, compute, latency, cost, license, security and limitations. Trading strategy archetypes are distinct from AI model families.

Keep literal `stair` and `STAI` unresolved unless primary project evidence resolves them; issue #26 describes a paper-specific STAIR/structure-aware retrieval research line, but do not silently collapse the literal terms. Keep `EPO` unresolved and treat equity, IPO/new listings and options as separate scopes.

## Operating constraints

- Keep PR #27 draft/open/unmerged and leave `main` untouched.
- No live brokerage orders, paid accounts, billing or provider secrets.
- ₹0/keyless mode must remain useful for deterministic and fixture-driven workflows.
- Hosted inference and real-time market data cannot be promised lifetime-free; expose degradation honestly.
- Do not claim production readiness or Windows runtime verification without corresponding evidence.
