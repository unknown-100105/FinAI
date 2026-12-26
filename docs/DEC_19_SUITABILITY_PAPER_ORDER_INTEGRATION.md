# Dec 19 — atomic suitability-gated paper-order integration

## Implemented on the review branch

The endpoint `POST /api/v1/paper-trading/orders/suitability-gated` is now wired through the existing paper-order API into the SQLite ledger's transaction-level suitability gate.

- Requires a client idempotency key and structured suitability evidence.
- Accepts BUY only; a rejected candidate raises before ledger state is mutated.
- Evaluates evidence after `BEGIN IMMEDIATE`, then applies the existing pause/kill-switch, per-order and per-position notional, cash, concentration and persisted stop-risk checks before commit.
- Replays with the same normalized order and evidence return the original simulated fill; changing the evidence under the same client id conflicts.
- Event-context freshness is recomputed inside the transaction from its timestamp and configured maximum age. A caller's `event_context_available=true` flag alone is insufficient.
- Persisted diagnostics explicitly report `source_authenticated=false`.

The legacy manual paper-order endpoint remains backward-compatible and is not described as suitability-approved. This feature is a paper simulator integration, not a live order path.

## Exact-head verification

Branch: `work/finai-completion-research`

Exact head checked: `eea7fe86bfebead4cfc1a6cfbe4114c5a95ee468`

Push workflows:
- [Full Python Regression #50498999675](https://github.com/unknown-100105/FinAI/actions/runs/50498999675) — success
- [Knowledge Substrate Research #50498999707](https://github.com/unknown-100105/FinAI/actions/runs/50498999707) — success
- [Core Validation #50498999662](https://github.com/unknown-100105/FinAI/actions/runs/50498999662) — success

Pull-request workflows:
- [Full Python Regression #50499001301](https://github.com/unknown-100105/FinAI/actions/runs/50499001301) — success
- [Research Schema Checks #50499001299](https://github.com/unknown-100105/FinAI/actions/runs/50499001299) — success
- [Agent Skills Validation #50499001304](https://github.com/unknown-100105/FinAI/actions/runs/50499001304) — success
- [Concept Bottleneck Research #50499001303](https://github.com/unknown-100105/FinAI/actions/runs/50499001303) — success
- [Knowledge Substrate Research #50499001244](https://github.com/unknown-100105/FinAI/actions/runs/50499001244) — success
- [Core Validation #50499001268](https://github.com/unknown-100105/FinAI/actions/runs/50499001268) — success

These results apply only to the exact SHA above. No local execution or Windows-on-user-machine runtime test is claimed.

## Remaining boundaries

- Market and event timestamps, costs, risk inputs and metadata are caller-supplied and unauthenticated.
- No authenticated live market/news feeds, point-in-time survivorship-safe universe or corporate-action feed is supplied.
- Venue-specific margin, borrow, funding, tax, expiry and settlement rules remain incomplete.
- Strategy-wide holdout/parameter robustness and production-grade cross-market execution assumptions remain incomplete.
- Hosted inference capacity and provider failover are not supplied; a keyless hosted service is not assumed free.
- Live brokerage execution remains disabled. Paper stops are local simulation metadata, not broker orders.

PR #27 stays draft/open/unmerged; `main` is untouched. No paid services, credentials, provisioning, billing or live orders were used.
