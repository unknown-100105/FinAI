# FinAI Completion and Evolution Roadmap

## Priority 0 — Finish and verify v1
- Repository branch integrity and recovery point
- Reproducible dependencies/runtime
- Backend tests, frontend build/lint, API/end-to-end flows
- Router, orchestration, provider fallback and keyless/offline path
- RAG quality and evidence provenance
- Finance engine reference/boundary correctness
- Policy/authority contracts
- Causal and risk subsystem training/validation status
- XAI claim/provenance correctness
- Paper-trading lifecycle and reconciliation
- Security, deployment, monitoring, rollback, recovery
- Release evidence and known limitations

## Priority 1 — Baseline benchmarks
Freeze datasets and test splits; measure current router, RAG, finance, risk/causal and response-verification systems. Record accuracy, coverage, latency, resource use, cost, calibration and failures.

## Priority 2 — Structured semantic research
Prototype financial semantic IR/FSFR, role assignment, multilingual equivalence, normalization, units, temporal slots, constraints and ambiguity handling. Paninian inspiration is a research framing, not a novelty claim.

## Priority 3 — Knowledge architecture and retrieval
Build an adapter-based evaluation harness for FTS5, FAISS, hybrid/RRF, hierarchy, STAIR (paper-faithful where possible), graph, ontology, temporal and exact lookup. Share provenance metadata and evaluate update/freshness behavior.

## Priority 4 — Concept-based and Next-Concept Modeling (NCM) research
Resolve acronyms and paper-specific definitions before implementation. Concept bottleneck/prototype/compositional methods are human-interpretable concept models; Next-Concept Modeling (NCM, arXiv 2610.14162) is coarse-to-fine text generation using hierarchical residual VQ codes. NCM's released checkpoints are task-specific and not financial; direct provider integration is deferred until a financial checkpoint, reproducible evaluation and target-device resource profile exist. See `research/ncm/README.md`. Evaluate concept fidelity and task accuracy for concept-based models separately from generation quality and latency for NCM.

## Priority 5 — Non-LLM reasoning alternatives
Evaluate deterministic engines, symbolic rules, statistics, optimization, graph algorithms, causal models, simulations, temporal/SSM candidates and LLM synthesis by task. Avoid generic cross-task leaderboards.

## Priority 6 — Intelligence mesh design
Router selects minimum-sufficient pathways; verifier checks outputs; policy controls actions; provenance and explanations are retained. LLM remains optional escalation for open-ended synthesis.

## Priority 7 — Integrate proven improvements
One candidate at a time, feature-flagged, shadow-tested, regression-tested, security-reviewed, with rollback. Publish architecture decision records and release evidence.

## Definition of done
No production claim without successful CI or local evidence on the exact commit. Research candidates are either benchmarked with results and a decision, or explicitly marked unimplemented/deferred. API-key-dependent live provider checks remain blocked until credentials exist.


## Dec 1 — Knowledge substrate provenance foundation
- Added isolated dependency-free `research/knowledge_substrate` evidence records with canonical HTTPS URI metadata, timezone validation, deterministic content digests and IDs, exact excerpt checks, and an in-memory evidence ledger.
- Added transparent reliability × linear freshness ranking and deterministic seeded synthetic benchmark. Reliability is an assumption; score is not calibrated truth or source credibility.
- Added URL safeguards for local/non-public hosts, embedded credentials, non-standard ports and credential-like query parameters.
- Added dedicated CI workflow for unit tests and benchmark.
- Production integration remains deferred: no durable store, ingestion adapter, claim-level citation propagation, source reliability calibration or conflict-resolution policy yet.


## Dec 1 — Provenance ranking API candidate
- Added an opt-in API `POST /api/v1/research/provenance/rank`, capability-discovery entry and 128 KiB request body guard.
- API accepts content/source metadata, computes deterministic content-derived IDs/digests, deduplicates exact records and rejects conflicting metadata, then ranks by assumed reliability × linear freshness.
- New API and middleware tests are included in Core CI; dependency-free package tests and a seeded benchmark run in dedicated research CI.
- Production RAG integration remains deferred: durable knowledge store, ingestion adapters, source calibration, claim-level citation propagation, conflicts and end-to-end relevance/citation tests remain necessary.
