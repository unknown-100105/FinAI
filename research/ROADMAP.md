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

## Priority 4 — Concept-based/NCM research
First identify what NCM denotes in each candidate paper. Implement concept bottleneck, prototype and compositional alternatives as separate baselines; do not use a single acronym to collapse distinct architectures. Evaluate concept fidelity and task accuracy.

## Priority 5 — Non-LLM reasoning alternatives
Evaluate deterministic engines, symbolic rules, statistics, optimization, graph algorithms, causal models, simulations, temporal/SSM candidates and LLM synthesis by task. Avoid generic cross-task leaderboards.

## Priority 6 — Intelligence mesh design
Router selects minimum-sufficient pathways; verifier checks outputs; policy controls actions; provenance and explanations are retained. LLM remains optional escalation for open-ended synthesis.

## Priority 7 — Integrate proven improvements
One candidate at a time, feature-flagged, shadow-tested, regression-tested, security-reviewed, with rollback. Publish architecture decision records and release evidence.

## Definition of done
No production claim without successful CI or local evidence on the exact commit. Research candidates are either benchmarked with results and a decision, or explicitly marked unimplemented/deferred. API-key-dependent live provider checks remain blocked until credentials exist.
