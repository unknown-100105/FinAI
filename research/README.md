# FinAI Research Lab

This folder is the isolated home for research-backed architecture candidates. Nothing here should change production routing or behavior unless a feature flag is enabled and the candidate has passed its relevant benchmark, regression, and security gates.

## Guiding principle

**Minimum sufficient intelligence:** use the least complex reliable mechanism that meets the task requirements. Deterministic arithmetic, explicit rules, structured data, statistical methods, graph algorithms, causal models, retrieval, concept systems, and LLMs are complementary; none is assumed to be the universal default.

## Research tracks

| Track | Research target | Initial benchmark |
|---|---|---|
| Financial Semantic IR (FSFR) | Explicit events, entities, semantic roles, values/units, conditions and temporal constraints | Role/entity/slot accuracy; multilingual consistency; ambiguity |
| Paninian-inspired semantics | Kāraka-like role abstractions and language-neutral event representation; careful attribution to source grammar | Cross-language equivalent queries map to the same IR |
| Concept/NCM | Concept-bottleneck, prototype, compositional, neural-concept candidates; don't conflate distinct definitions of NCM | Concept fidelity, task accuracy, robustness, explainability |
| Structure-aware retrieval/STAIR | Reproduce the actual STAIR paper method where feasible; distinguish from generic hierarchical retrieval | Recall@K, section/leaf accuracy, context completeness, citation accuracy |
| Knowledge substrate | Fact, concept, rule, graph, document, temporal stores with common provenance | Query-specific precision, freshness, provenance coverage |
| Retrieval alternatives | FTS5, FAISS, hybrid/RRF, hierarchy/STAIR, graph, ontology, temporal, direct lookup | Retrieval recall, precision, latency, update cost |
| Non-LLM reasoning | Deterministic, symbolic, statistical, graph, causal, simulation, optimization | Correctness, calibration, constraint satisfaction, reproducibility |
| Intelligence routing | Minimum-sufficient pathway; optional LLM escalation | Accuracy/cost/latency trade-offs, safe fallback rate | Prototype: `research/msi` planner, local-first and capability/budget/latency-aware |

## Experiment lifecycle

1. Literature and prior-art discovery (paper, code, patents, claims and limitations).
2. Specify one task and one falsifiable hypothesis.
3. Freeze dataset, splits, and baseline.
4. Prototype in an isolated package.
5. Run reproducible offline/keyless tests.
6. Benchmark and ablate.
7. Record decision: **REPLACE / ADD / HYBRIDIZE / DEFER / REJECT**.
8. Integrate only behind explicit feature flag after approval and CI evidence.

## Research card template

Each candidate should document:
- ID/title and category
- Primary sources and implementation links
- Problem and hypothesis
- Existing FinAI baseline
- Dataset, split, leakage controls
- Metrics and expected resource budget
- Prototype, tests and commands
- Results with commit SHA
- Limitations, failure cases and reproducibility
- Decision and integration status

## Resource constraints

The developer environment has previously been described as a Windows laptop with an RTX 4060 Laptop GPU (8 GB VRAM), 16 GB RAM, and no provider API keys. Research must prioritize CPU/keyless tests, small models, reproducible fixtures, and realistic memory budgets. GPU experiments must be optional and never required for baseline test execution.

## Production boundary

Research modules must not write user accounts, place trades, move money, or change portfolio state. Experimental routing and model outputs are advisory/read-only until a separately reviewed production integration is approved.

## Additional candidate — inverse portfolio stress sensitivity

- Module: `research/portfolio_risk/reverse_stress.py`
- Purpose: solve for a common market shock that reaches a user-defined portfolio loss target while holding sector, asset-class and holding shocks constant.
- CLI: `python scripts/run_reverse_stress.py --input research/portfolio_risk/examples/target_loss_25.json`
- Validation: forward/inverse round-trip tests plus fixed-seed ablation across market-only, market+sector, market+asset-class and all-shock-layer scenarios. CI enforces a maximum reconstruction error of 0.001 percentage points.
- Status: **isolated research candidate; not a production API or forecast**. See `research/portfolio_risk/README.md` for method and limits.


## Additional candidate — directed stress propagation

- Module: `research/portfolio_risk/propagation.py`
- Purpose: propagate user-entered shocks across a directed acyclic exposure graph using explicit edge transmission percentages, deterministic topological ordering, and bounded shock clipping.
- CLI example: `python -m research.portfolio_risk.propagation --input research/portfolio_risk/examples/dag_propagation.json`
- Benchmark: `python -m research.portfolio_risk.propagation_benchmark --cases 200 --seed 20261201`; seeded synthetic DAGs compare direct-only and propagated loss, graph size and runtime.
- Status: **research-only, not integrated into production**. The graph and coefficients are assumed inputs; this is not causal discovery, causal inference, or a calibrated systemic-risk estimate. See `research/portfolio_risk/README.md`.


## STAIR research status update

- Implemented a CPU/keyless ToC-aware lexical baseline at `research/stair/retriever.py` with title-only and title+ancestor+excerpt scoring modes.
- Added a tiny hand-authored six-query benchmark comparing Recall@1, Recall@3 and MRR; CI executes it.
- This is a retrieval baseline, not paper-faithful STAIR. The actual paper's synthetic-query training and ToC-conditioned generative leaf selection with valid-target constraints are deferred pending an appropriate corpus, split, model/training budget and external benchmark. The six-query fixture is not evidence of generalized improvement.


## Next-Concept Modeling (NCM) feasibility

NCM is now documented as a separate architecture candidate at `research/ncm/README.md`. The term is explicitly resolved to **Next-Concept Modeling** (hierarchical residual VQ codes generated coarse-to-fine), not a human-readable concept bottleneck. Upstream task checkpoints are not financial models. Decision: defer provider integration until a finance-trained checkpoint, reproducible training/evaluation and target-device memory profiling exist. No NCM weights or GPU dependencies are added to the keyless default.


## Financial concept bottleneck candidate

- Module: `research/concepts`; transparent lexicon/rule-based extractor with selected English, Tamil, and Hindi aliases.
- Concepts: budgeting, cash flow, emergency fund, debt, credit health, interest cost, investing, diversification, risk tolerance, horizon, liquidity, inflation, fees, tax, insurance, fraud prevention, retirement, market volatility, savings, and payment security.
- Includes compositional co-occurrence signals (debt+interest, risk+horizon+investment, fraud+payment security) with explanation and explicit educational—not advice—scope.
- Benchmark: 40 hand-authored prompts comparing English-only vs multilingual alias coverage, top-1 accuracy and micro P/R/F1 by language. CI checks candidate fixture coverage and uploads the JSON result.
- Decision: **DEFER production integration**. This is a lexical baseline, not a semantic model, parser, calibrated classifier, or Next-Concept Modeling implementation. See `research/concepts/README.md`.


## Cyclic stress feedback research candidate

- Module: `research/portfolio_risk/cyclic_propagation.py`; allows cyclic exposure networks and solves a bounded fixed point synchronously.
- Convergence safeguard: per-node incoming coefficients must be <=90% to guarantee contraction; the solver reports iterations and final max-delta and fails on non-convergence.
- Coverage: 13 unit/CLI/benchmark tests, input order determinism, closed-form 2-node feedback check, clipping, schema/bounds, duplicate IDs/edges, invalid graphs, and mutation safety.
- Benchmark: `python -m research.portfolio_risk.cyclic_propagation_benchmark --cases 200 --seed 20261201`. The local 200-case synthetic run reported mean direct-only loss 3.28997630%, cyclic sensitivity loss 4.02849737%, difference +0.73852106 percentage points. This is a synthetic assumption-driven result, not empirical causal evidence.
- Decision: **DEFER production**. It is algebraic sensitivity feedback, not a temporal contagion or calibrated causal/systemic-risk engine.


## Knowledge substrate provenance candidate

- Package: `research/knowledge_substrate` (dependency-free, isolated).
- Evidence record: canonical HTTPS URI, title, timezone-aware retrieval timestamp, SHA-256 content digest, excerpt, evidence-kind tag, and an assumed reliability value.
- The in-memory ledger is deterministic and rejects conflicting metadata for an identical content-derived evidence ID. The digest can be verified against the source text later.
- Freshness ranking uses a transparent linear age window multiplied by the user-supplied reliability. It is **not** a probability of truth, source trust, or calibrated ranking.
- URL metadata rejects credentials, local/non-public addresses, non-standard ports and credential-like query strings. It does not fetch or prove that a source is legitimate.
- Test command: `python -m unittest discover -s research/knowledge_substrate/tests -v`; benchmark: `python -m research.knowledge_substrate.benchmark --cases 200 --seed 20261201`.
- CI: `.github/workflows/research-knowledge-substrate.yml`.
- Decision: **DEFER production integration** until durable storage, ingestion hooks, conflict resolution, provenance propagation through retrieved chunks and answer claims, source reliability calibration, and end-to-end evaluation are implemented.


## Knowledge substrate provenance candidate (API opt-in)

- Added dependency-free `research/knowledge_substrate` metadata, content digest verification, exact excerpt validation, deterministic IDs, in-memory ledger, and freshness/reliability scoring.
- Optional research API: `POST /api/v1/research/provenance/rank`; flag `FINAI_ENABLE_PROVENANCE_RESEARCH=1`; advertised as `provenance_ranking` only while enabled.
- Request guard: 128 KiB streamed body cap; 20 records max; 5,000 characters content per record.
- Tests/benchmark are isolated and keyless. The endpoint does not fetch, fact-check, persist, or yet propagate provenance through production RAG answer claims.
- Decision: **DEFER production RAG integration** pending durable storage, ingestion adapters, claim-level citation propagation, conflict resolution, source calibration, and end-to-end evaluation. Details: `research/knowledge_substrate/README.md`.



## Model and technology decision catalog

The complete 32-category reference list, current applicability status, alternatives, benchmark requirements, hardware/cost constraints and model-profile design are in `docs/AI_MODEL_TECHNOLOGY_MATRIX.md`. It is a catalog and evaluation checklist, not a mandate to implement every family. No predictive benchmark is claimed without a reproducible task-specific dataset and holdout.
