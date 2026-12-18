# FinAI engineering handoff — 19 December 2026

## Exact branch state

- Repository: `unknown-100105/FinAI`
- Working branch: `work/finai-completion-research`
- PR: [#27](https://github.com/unknown-100105/FinAI/pull/27), draft/open/unmerged, base `main`
- Issue: [#26](https://github.com/unknown-100105/FinAI/issues/26), open
- Main remains untouched. No live orders, credentials, paid resources or billing were used.

## Recovered exact-head CI failure and repair

At parent head `357401fdf261941b35b5aa9aeb666c718e2107e5`, Actions completed with:
- Full Python Regression: failure
- Core Validation: failure
- Knowledge Substrate Research: success
- PR Agent Skills, Knowledge Substrate, Concept Bottleneck and Research Schema: success

Both failing Python jobs had one common test failure:
`tests/test_paper_risk_limits.py::test_limit_formatter_uses_bounded_decimal_context`
raised `NameError: format_limit is not defined`. The production helper existed in `paper_trading/risk_limits.py`; the regression module had omitted it from its import list. The test now imports `format_limit` explicitly. This is a test collection/name-resolution repair; no risk-limit implementation or enforcement semantics were changed.

Repair commit: `947fb6a01c580d89ef443facfe68432778e0a679`.

**Verification:** the repair commit has been pushed to the PR branch. Exact-head Actions must complete on this SHA before the test tranche can be marked verified. No local test execution is claimed.

## Existing application scope — status summary

| Area | Implemented | Tested | Integrated | Verified on current head |
|---|---|---|---|---|
| Deterministic finance calculators and portfolio summaries | Yes | Yes | Yes | Pending after repair |
| Trading Intelligence technical scanner, four OHLC rule strategies, next-bar backtest, costs and risk sizing | Partial | Yes | Yes | Pending after repair |
| Walk-forward research and expanding-window evaluation | Partial; caller-supplied bars and fixed rules | Yes | API integrated | Pending after repair |
| Options payoff / Greeks | Partial; explicit assumptions and European-style models | Yes | Options Lab | Pending after repair |
| Pairs/statistical-arbitrage research | Research adapter | Yes | Research API | Pending after repair |
| Paper ledger, persistence, idempotency, notional/concentration and stop-risk limits | Paper-only | Yes | API/UI | Pending after repair |
| Local OHLC history store | User-provided datasets; checksums detect post-import tampering, not source authenticity | Yes | Trading workspace | Pending after repair |
| Local RAG, multilingual routing and research/provenance foundations | Existing modules | Existing CI jobs | Partial | Knowledge Substrate job passed on parent; re-run required for repaired head |
| Live feeds, broker execution, hosted inference capacity | Not configured | Not applicable | Disabled/optional | Outstanding external dependency |

Important trading boundaries:
- Candidate suitability preview and persisted-ledger BUY reservation are not yet one atomic strategy-to-order pipeline.
- User-provided prices/timestamps and checksums do not authenticate a market-data vendor or guarantee correctness.
- Point-in-time survivorship-safe universes, corporate actions, venue-specific margin/borrow/funding/tax/settlement, and realistic market impact remain outstanding.
- Walk-forward results are research diagnostics, not proof of profitability; parameter selection, holdout governance and multi-market robustness remain incomplete.
- Paper stops are local metadata, not broker-side orders. Live brokerage execution remains disabled.

## Technology/model selection policy

FinAI should use the smallest justified model set, not load the 620+ model catalogue as runtime models. The reference taxonomy is:

1. Language & Reasoning
2. Transformer architectures
3. Classical ML
4. Deep Learning
5. Sequential & Time-Series
6. Statistical Forecasting
7. Graph & Network
8. Causal AI
9. Bayesian & Probabilistic
10. Reinforcement Learning
11. Multi-Agent
12. Anomaly & Fraud
13. Clustering & Unsupervised
14. Dimensionality Reduction & Representation
15. Generative AI
16. Computer Vision
17. Speech & Audio
18. Multimodal
19. Embedding & Retrieval
20. Memory & Knowledge
21. Optimization & Search
22. Robotics & Control
23. Symbolic & Logic
24. Decision Intelligence
25. Game Theory
26. Digital Twin & Simulation
27. Financial & Quantitative
28. Biological-Inspired
29. Self-Learning & Adaptive
30. AI Architecture & Intelligence Frameworks
31. Non-model Intelligence Engines
32. Meta-intelligence

Model families are distinct from trading strategies. Deterministic finance/risk rules, statistical/econometric methods, calibrated classical ML, probabilistic simulation, causal/graph research and optimization are candidates only where a concrete use case and evaluation justify them. Deep models, reinforcement learning, multi-agent orchestration and hosted LLM specialists remain research/optional until validated. Vision, speech/audio, robotics/control, biological-inspired and generative media are out of scope absent a real financial workflow. Do not invent performance metrics; benchmark accuracy/calibration, latency, CPU/GPU/RAM/VRAM, cost, maturity, licensing, security and maintainability before promoting a model.

Default selection must honor the user's Windows 11 / RTX 4060 8GB / 16GB RAM / i5-12450HX constraints, but the deployment clarification is cloud-first: do not ask users to download large weights or local inference runtimes. Keep deterministic/local paper functionality available without a model provider. A hosted inference endpoint requires an operator and capacity; it is not presumed permanently free. Python remains the data/research layer, TypeScript the UI, SQLite local persistence. Rust is deferred unless a measured performance or safety boundary warrants it.

## Unresolved terms and scope

- Preserve literal `stair` and `STAI` separately until evidence establishes whether either means STAIR/structure-aware retrieval or another concept. Do not silently rename.
- `EPO` remains unresolved. Equity, IPO and options are separate explicit domains; do not treat EPO as a known instrument acronym.
- Trading styles and markets beyond the implemented four OHLC rules, pairs research and European options are catalog/research scope, not verified live capability.
- Scalping remains simulation/research only.
- Arbitrage monitors must say simulated unless authenticated venue feeds exist.

## Zero-recurring-cost / deployment boundary

A ₹0 path can run deterministic APIs, local SQLite, imported historical data, synthetic fixtures, paper trading and local retrieval without hosted inference. A permanently free hosted model endpoint or reliable real-time multi-venue market feed cannot be promised. Providers must remain optional, with their terms, quotas, region restrictions, licensing and likely costs disclosed. No trial credits, paid account, provisioning or billing without explicit authorization.

## Dec 19 — signed expected-edge abstention correction

The shared suitability gate previously validated `gross_edge_bps` as non-negative. A negative expected edge is a valid model/risk estimate and should produce an explicit `NO_TRADE`, not a request-validation exception. The gate now accepts any finite signed edge while continuing to reject booleans and non-finite values. Fees, slippage, risk amounts and thresholds remain finite and non-negative.

- Implementation: [34f6c6e](https://github.com/unknown-100105/FinAI/commit/34f6c6ea874c41e652be64189b0116194a48d617)
- Regression: [a81dc3b](https://github.com/unknown-100105/FinAI/commit/a81dc3bd4fb300492e8de351ce7c6acb447debbd)
- Follow-up API correction: [dc5f51c](https://github.com/unknown-100105/FinAI/commit/dc5f51c60be592b13b0d5596ffda89f1b0fd281e) permits the bounded signed edge domain (`-100000..100000`) at the HTTP schema boundary; [0ed10d2](https://github.com/unknown-100105/FinAI/commit/0ed10d2937d6956765cd5f5c041667835bb7c52f) tests the actual endpoint response.
- Added assertion: negative gross edge with positive costs returns `NO_TRADE`, retains the signed gross/net edge in the decision, and reports both cost-over-edge and below-minimum reasons. The API and domain gate now agree on signed-edge semantics.
- This is a deterministic suitability-domain correction; it does not generate alpha or authorize orders.

## Dec 19 — exact-head CI recovery

The previous PR head `abae0169014f458145ad2a7799194ffd184d8d3f` has six completed successful PR workflows: Core Validation, Full Python Regression, Knowledge Substrate Research, Concept Bottleneck Research, Agent Skills Validation and Research Schema Checks. Three push workflows also completed successfully. These results verify that prior head only.

The new signed-edge implementation and regression commits above must be re-run by GitHub Actions. No local test execution or Windows runtime verification is claimed.

## Next verification gate

1. Wait for push and pull_request workflows on the latest branch head after the signed-edge regression.
2. If any fail, inspect exact job logs, fix the cause on this branch, and repeat exact-head verification.
3. Keep PR #27 draft/open/unmerged and keep `main` unchanged.
4. Record only exact-head Actions results; prior green runs do not verify later commits.
5. Windows interactive runtime, real feeds, broker APIs and hosted inference remain external verification items.
