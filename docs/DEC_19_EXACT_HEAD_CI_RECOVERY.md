# Dec 19 exact-head CI recovery — scanner overflow guard

Recovered PR #27, issue #26, branch history and GitHub Actions directly from GitHub.

- Branch: `work/finai-completion-research`
- Exact code head checked: `8b53d23833a1ede5eb4ec6cd6b5fdba58a322464`
- PR #27 remains open, draft, unmerged; base is `main`.
- `main` was not modified.

All six workflows returned for this exact PR head completed successfully:

| Workflow | Run | Result |
|---|---:|---|
| FinAI Full Python Regression | [50443396550](https://github.com/unknown-100105/FinAI/actions/runs/50443396550) | success |
| FinAI Concept Bottleneck Research | [50443396570](https://github.com/unknown-100105/FinAI/actions/runs/50443396570) | success |
| FinAI Knowledge Substrate Research | [50443396566](https://github.com/unknown-100105/FinAI/actions/runs/50443396566) | success |
| FinAI Research Schema Checks | [50443396546](https://github.com/unknown-100105/FinAI/actions/runs/50443396546) | success |
| Agent Skills Validation | [50443396542](https://github.com/unknown-100105/FinAI/actions/runs/50443396542) | success |
| FinAI Core Validation | [50443396597](https://github.com/unknown-100105/FinAI/actions/runs/50443396597) | success |

This corrects the prior PR-body statement that no exact-head Actions runs were found. The latest code tranche includes scanner suitability numeric-overflow rejection and regression coverage. The CI evidence above applies to the exact SHA shown, not future commits.

## Scope status / limits

The current branch contains deterministic trading analysis/scanning, strategy and market catalogues, options research, paper ledger and risk controls, backtest/walk-forward primitives, attribution, alerts, RAG, model/technology rationale and research namespaces. This is a partial implementation, not a completed production trading platform.

Still outstanding or externally blocked: atomic strategy-suitability-to-persisted-ledger BUY reservation; authenticated real-time market/news feeds and point-in-time survivorship/corporate-action data; venue-specific margin, borrow, funding, tax and settlement; strategy-wide holdout/parameter robustness; hosted inference capacity and provider failover; Windows runtime on the user's machine. Real feed and hosted inference capacity cannot be promised as lifetime-free. Live brokerage stays disabled; no live orders or paid resources were used.

Literal `stair` and `STAI` remain separate unresolved terms; `EPO` remains undefined. Equity, IPO and options are treated as distinct scopes. The 32-category model taxonomy is a reference catalogue, not an implementation mandate. Trading styles are distinct from AI/model families. Python remains the research/data layer, TypeScript the UI, SQLite local persistence; Rust is not added without measured justification. The deterministic/fixture path remains the ₹0 baseline; hosted AI and real-time data require external capacity/providers and are not represented as free.
