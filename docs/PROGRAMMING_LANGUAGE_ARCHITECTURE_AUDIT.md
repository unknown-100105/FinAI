# FinAI programming-language and runtime architecture audit

**Audit baseline:** `work/finai-completion-research` at `7815417332261db5d436ce270fea1a917cb950b4`  
**Purpose:** decide where another programming language is technically superior, and prevent unnecessary rewrites.  
**Status:** repository inventory and architecture-level decision completed; exhaustive line-by-line review and comparative benchmarks remain open. This document is not a claim that all 600 files have been manually reviewed.

## 1. Repository inventory

The recursive Git tree at the audit baseline contains 600 files:

| Extension | Count |
|---|---:|
| Python | 432 |
| Markdown | 86 |
| CSS | 18 |
| TSX | 20 |
| TypeScript | 5 |
| JSON | 20 |
| JSONL | 2 |
| YAML | 6 |
| Other (HTML, text, PowerShell, examples, gitignore) | 11 |

This is an extension inventory, not a measure of executable source lines or runtime importance. The repository is predominantly Python with a React/TypeScript frontend and a Windows PowerShell launcher.

## 2. Decisions

| Boundary | Current implementation | Decision | Evidence required before changing |
|---|---|---|---|
| HTTP/API and orchestration | Python / FastAPI | **Keep Python** | A measured concurrency or latency limit that cannot be addressed with async I/O, worker isolation or deployment configuration |
| Financial arithmetic, portfolio accounting and risk gates | Python, Decimal-backed where appropriate | **Keep Python** | A formally specified, independently tested kernel whose measured cost dominates end-to-end latency; preserve exact rounding and accounting semantics |
| Quantitative research, econometrics and ML | Python | **Keep Python** | No migration: Python has the strongest interoperability with the existing scientific stack. Native extensions may accelerate selected kernels without moving the whole subsystem |
| Strategy scanner and OHLC backtesting | Python | **Keep initially; benchmark** | Profile representative workloads and compare a native implementation on identical fixtures, with output parity and realistic data sizes |
| Order-book depth and market-event processing | Python | **Benchmark candidate for Rust** | Sustained throughput/latency or allocation pressure shown by a reproducible profile; then isolate a pure deterministic kernel behind a stable interface |
| Paper ledger and SQLite transactions | Python + SQLite | **Keep Python** | Demonstrated lock contention or multi-process throughput bottleneck. Rust does not solve SQLite's single-writer constraints by itself |
| RAG and knowledge retrieval | Python + SQLite FTS5 + optional FAISS | **Keep Python** | Retrieval-quality or vector-search bottleneck should first be addressed by index, batching and model choice; language rewrite is not a retrieval-quality fix |
| Frontend | TypeScript + React | **Keep** | No evidence that a framework/language migration improves the existing UI enough to justify a rewrite |
| Local persistence | SQLite / SQL | **Keep** | Move to a server database only for a multi-user hosted deployment with operational requirements that justify it |
| Infrastructure gateway / streaming services | Not currently established as a separate service | **Go is conditional, not selected** | A separately deployable high-concurrency service with measured I/O fan-out, clear ownership and a need for independent scaling |
| Numerical native kernels | No Rust/C++ production boundary established | **Do not add yet** | Benchmark and prove correctness, packaging, ABI, observability and maintenance benefits |

## 3. Why a broad rewrite is not justified

1. Python is already the natural integration language for the current finance, econometrics, data and ML dependencies. Rewriting those modules would add interfaces and duplicate implementations without evidence of better results.
2. Rust is a credible choice for a small number of CPU-bound, allocation-heavy, deterministic kernels. It is not automatically faster end-to-end when API, serialization, database and provider latency dominate.
3. Go is useful for independent network services, but the current codebase does not establish a separate service boundary whose concurrency needs justify operating another runtime.
4. C++ would add build and ABI complexity while overlapping Rust's proposed use. Do not introduce both for the same kernel.
5. SQL is already the correct language for database constraints, indexed queries and transactional updates. Move suitable work into SQL rather than introducing another service.
6. A second implementation of financial arithmetic creates parity and rounding risks. Keep one authoritative implementation unless a native kernel has a formal equivalence suite.

## 4. Candidate benchmark protocol

No language migration may be approved from intuition alone. For each candidate kernel:

- Capture a baseline on the same machine, runtime versions, input data and commit.
- Use representative small, median and stress-size workloads; publish input sizes and repetitions.
- Measure wall-clock p50/p95/p99, throughput, peak RSS, CPU utilization and allocation volume where available.
- Separate kernel time from serialization, Python/native boundary, database and network time.
- Compare deterministic outputs, including edge cases, rounding, ordering, error behavior and abstention.
- Run repeated trials and report raw results, environment and variance. Never invent or extrapolate benchmark numbers.
- Include Windows 11 build/install friction, wheel availability, debugging, CI, security updates and maintainer cost.
- Keep the Python implementation as the reference until the native candidate passes parity and CI.
- Adopt only when improvement is material for a user-visible bottleneck and outweighs integration/maintenance cost.

### Candidate workload order

1. Profile `trading_intelligence/order_book.py` and `trading_intelligence/backtest.py`.
2. Profile portfolio scenario and stress loops after establishing representative portfolio sizes.
3. Only then consider Rust kernels. Do not migrate FastAPI, RAG, the paper ledger or the entire trading package as a unit.

## 5. Required engineering shape if Rust is justified

- Keep Python as the orchestration and reference layer.
- Extract a narrow, pure kernel with explicit typed inputs/outputs and bounded input sizes.
- Use a maintained Python binding (for example, PyO3/maturin) only if benchmarked boundary overhead is acceptable.
- Do not pass SQLite connections, mutable Python objects or untrusted provider payloads across the boundary.
- Validate inputs before crossing the boundary; return structured errors, not panics.
- Keep a Python reference implementation and property-based / differential tests.
- Build and test Windows x86-64 wheels in CI; verify clean-machine installation.
- Keep native dependencies optional until packaging and fallback are proven.

## 6. Immediate repository-level recommendations

- Preserve Python + FastAPI, TypeScript + React, SQLite and SQL.
- Add profiling before optimization; avoid premature microservice decomposition.
- Keep deterministic finance/risk authority outside LLMs and external providers.
- Keep live trading disabled and paper execution isolated.
- Keep optional model dependencies out of the keyless baseline.
- Treat language choice as a subsystem decision, not a repository-wide preference.

## 7. Follow-up source review and correctness work

A follow-up review of `portfolio/engine.py` found that portfolio valuation converted untrusted values to `float` and checked only negative values. NaN and infinity could therefore pass those checks and contaminate valuation totals. The engine now rejects booleans and non-finite quantity, price and cost-basis values, checks arithmetic overflow in market values and aggregate totals, rejects non-finite return observations and risk-free rates, and rejects periodic returns below -100% in drawdown calculations. Regression cases were added in `tests/test_portfolio_engine.py`. These changes are committed on the review branch; exact-head CI is pending and no test pass is claimed yet.

## 8. Remaining work / honest status

The tree inventory is complete for the recorded baseline. Representative files inspected include the strategy backtester, order-book walker, risk allocator, walk-forward evaluator, paper ledger, hybrid retriever, hybrid orchestrator, API entrypoint and React application. The current source inventory shows Python is the dominant language and TypeScript is already used for the UI.

Still required before calling the audit exhaustive:

- Read and map every executable source file and its import/dependency relationships.
- Run static analysis, dependency vulnerability/license review and complexity profiling.
- Execute baseline tests and benchmark suites in a reproducible environment.
- Profile representative end-to-end workloads on the target Windows laptop.
- Record measured candidate comparisons and decide whether any Rust/Go kernel is worth introducing.

**Conclusion:** no whole-project language migration is approved at this stage. Python/TypeScript/SQL remain the right architecture. Rust is the only near-term candidate worth profiling for isolated hot kernels; Go and C++ are deferred until a concrete service or library requirement is demonstrated. This is a deliberate engineering decision, not a claim that all code has already been exhaustively reviewed.
