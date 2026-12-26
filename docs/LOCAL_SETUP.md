# Local FinAI setup (offline-first demo)

## Requirements
- Python 3.11+
- Node.js 20+
- Git

## One-command Windows launch
From the repository root in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-finai.ps1
```
The script installs core dependencies when needed, starts the backend and frontend on loopback, and opens the frontend. If a local API/frontend is already healthy it reuses it; conflicting ports are reported. This launcher has a Windows parser check in CI but still needs a real Windows runtime smoke test.

## Start the backend manually
From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to explore the API. Health check: http://127.0.0.1:8000/health

The knowledge-search endpoint is `POST /api/v1/knowledge/search`; it returns local
evidence, retrieval mode, warnings and source links. Build the corpus first using
the instructions below.

Knowledge Search, general-chat lexical RAG fallback, and the orchestrator's retrieved-evidence path attach an ephemeral evidence identity when the source URL is valid HTTPS and excerpt passes provenance validation. The identity contains an evidence ID, SHA-256 digest of the excerpt, canonical source URI and retrieval timestamp. It is generated at query time; it is **not automatically persisted**. Saving retrieved excerpts to the local ledger remains an explicit action in the optional provenance research panel. A digest identifies the exact local content; it does not authenticate the external source or verify factual accuracy. Results without a safe HTTPS source omit the identity. Chat retrieval is lexical-only and never auto-loads embedding weights.

## Start the frontend
In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. If the backend is hosted elsewhere, create
`frontend/.env.local` with `VITE_API_BASE_URL=http://your-host:8000`.

The local connector accepts only literal loopback IP endpoints (127.0.0.1
or ::1), not hostnames, ignores system proxies, and rejects HTTP redirects. This prevents a configured
local model service from redirecting prompts or retrieved evidence to another host.

## Local historical market-data store

User-supplied OHLCV datasets saved from the Trading Intelligence workspace are
stored in `data/market_data.sqlite3` by default. Override the location with
`FINAI_MARKET_DATA_DB`. This database is separate from paper-trading history.
The Trading Intelligence screen can list and reload saved datasets across app
restarts. It records a source label and content checksum, but does not authenticate
the original source or turn uploaded history into live market data. Synthetic demo
candles cannot be saved as user-supplied datasets.

## Optional keyless local language model

FinAI can use a local OpenAI-compatible chat-completions server. The connector
is loopback-only (127.0.0.1 or ::1), does not send requests to
cloud providers, does not require an API key, and never downloads model weights.
It is disabled until both settings below are supplied to the backend process.

Example for a local server exposing an OpenAI-compatible /v1 API:

    $env:FINAI_LOCAL_LLM_BASE_URL = "http://127.0.0.1:11434/v1"
    $env:FINAI_LOCAL_LLM_MODEL = "your-exact-model-id"
    $env:FINAI_LOCAL_LLM_TIMEOUT_SECONDS = "30"
    python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Use the exact model ID reported by your local server. The example URL is a
common local-server address; FinAI does not install or start that server for you.
No API key is needed or read by this connector.

Check configuration without sending a request:

    Invoke-RestMethod http://127.0.0.1:8000/api/v1/system/local-model-status

Opt in to a bounded loopback /v1/models plus /v1/chat/completions probe:

    Invoke-RestMethod "http://127.0.0.1:8000/api/v1/system/local-model-status?probe=true"

READY means the server listed the exact configured model ID and returned a
non-empty response to a fixed, non-sensitive test prompt. This verifies inference
availability only; it does not measure model quality, multilingual accuracy or
financial correctness. The probe does not send user questions or retrieved documents.
The chat response reports the local model ID and includes retrieved source links
when the local corpus returns evidence. If the server is absent or fails, FinAI
falls back to deterministic finance cards and/or literal local evidence excerpts.
EMI/SIP/compound calculations remain deterministic and are never delegated to
the language model.

Chat supports English, Tamil, Telugu, Kannada and Malayalam response selection,
plus Neutral, Financial Hype Man and Stern Accountant personas. Persona changes
affect tone only; they cannot weaken evidence, risk or calculation controls.
The local model response is not independently fact-verified and must not be
treated as a live quote, professional advice or a calibrated trading signal.

## Keyless functionality
- Chat provides small offline knowledge cards and routes EMI/SIP/compound-interest
  requests to deterministic calculators.
- General chat questions not covered by offline cards attempt a keyless lexical retrieval from the built local corpus. It returns verbatim excerpts, HTTPS source links when available, and content evidence IDs/digests rather than inventing a synthesis. If retrieval is missing or fails, chat keeps the offline fallback. Chat does not auto-load embedding models.
- EMI, SIP, compound-interest, monthly budget analysis and portfolio endpoints are deterministic.
- Paper trading uses a persistent SQLite ledger with simulated cash, fills, fees, holdings, and order history. It does not connect to a broker. The `GET /api/v1/paper-trading/summary` endpoint reports all-history realized performance, fees, sell-order win rate, profit factor, turnover, equity return and per-symbol aggregates.
- Market and crypto endpoints return `PROVIDER_UNCONFIGURED` and empty data until
  real providers are configured. They never label demo data as live.
- The model registry describes registered model candidates; actual local model
  downloads and live provider readiness are not guaranteed.
- No real bank accounts, card operations, payments or trade execution are exposed
  by this demo API.

## Paper-trading order idempotency

The simulator order API accepts an optional `client_order_id` (1–64 ASCII letters, digits, dots, hyphens, underscores or colons). When supplied, a repeated request with the same identifier and normalized order parameters returns the original simulated order without changing cash or positions. Reusing an identifier for different parameters returns HTTP 409. The browser generates one identifier per order form attempt and retains it after an error, rotating it after a successful order or form edit. This protects against duplicate requests caused by a retry; it is not a broker-side idempotency guarantee.

Paper-trading backups now use schema v2 and include idempotency metadata for keyed orders. Schema v1 backups remain accepted.


## Paper-trading backup export

From the Paper Trading workspace, use **Export backup** to download a versioned
JSON snapshot. The same download is available at
`GET /api/v1/paper-trading/export`. It contains the simulator account summary
and complete order history (not only the most recent 200 orders), with a UTC
export timestamp. It does not include the database path, provider secrets, or
real account information. Restore is also available at
`POST /api/v1/paper-trading/import` or through **Restore backup** in the Paper
Trading workspace. It requires explicit confirmation, validates the imported
ledger against replayed fills, and replaces the account atomically. A streamed
request-body guard rejects imports larger than 10 MB before FastAPI parses the
JSON; the validator separately limits order history to 50,000 entries.

## Local API rate limit

The local API applies a process-local sliding-window limit to mutating `/api/` requests by direct client IP (default: 120 requests per minute). It does not trust `X-Forwarded-For`. Set `FINAI_RATE_LIMIT_PER_MINUTE=0` to disable for a local development session, or change it to a non-negative integer to adjust the threshold. This is a development safety guard, not a distributed production rate limiter; deployments behind proxies need a trusted-proxy-aware gateway or rate-limiting service.

## Monthly budget analysis
`POST /api/v1/finance/budget` accepts `monthly_income`, an optional `monthly_savings_goal`, and a `monthly_expenses` object with categories (`housing`, `utilities`, `groceries`, `transport`, `healthcare`, `insurance`, `debt_payments`, `education`, `entertainment`, `subscriptions`, `other`). It returns cash-flow surplus/deficit, expense and savings ratios, essential/discretionary totals, debt-to-income, a category breakdown and transparent heuristic insights. All inputs are user-supplied; no data is saved. The budgeting thresholds are guidelines, not personalized advice.

## Target-weight rebalancing planner

The Portfolio workspace includes a keyless rebalancing planner. Enter target weights
for each unique holding (case-insensitive) and calculate target market values,
weight drift, indicative BUY/SELL/HOLD directions, trade notionals and fractional
units rounded to 8 decimals. Targets must cover all unique holdings and sum to
100% (tolerance 0.0001 percentage points).

API: `POST /api/v1/portfolio/rebalance-plan`

Example request:

```json
{
  "assets": [
    {"name": "Alpha", "quantity": 5, "current_price": 100},
    {"name": "Beta", "quantity": 5, "current_price": 100}
  ],
  "target_weights": {"Alpha": 75, "Beta": 25},
  "cost_assumptions": {"commission_bps": 10, "slippage_bps": 25, "sell_tax_bps": 50}
}
```

Cost assumptions are optional and default to zero. Rates are entered in basis
points (1 bp = 0.01%) and limited to 0–1000 bp each. The planner estimates
commission and slippage on both buy and sell notionals and sell-tax only on
sell notionals; each component is rounded to cents per holding. It reports
estimated costs, buy/sell cost totals, net cash outflow and cash required.
The cash flow convention is positive for cash needed and negative for cash
released. This is a simplified sensitivity estimate—not an exchange/broker charge
schedule or tax calculator. It excludes minimum charges, GST, stamp duty,
regulatory/exchange charges, actual tax rules, liquidity, lot sizes, and execution.

This planner is informational only and never executes orders. Cash is included
only when entered as a holding. Rounding and price movement can make buy/sell
totals differ slightly.

## Portfolio allocation and diversification report

The existing `POST /api/v1/portfolio/analyze` endpoint now also returns an
`allocation` report. Each holding may include optional `sector` and
`asset_class` labels (each up to 80 characters). The Portfolio workspace exposes
these optional fields. Blank labels are grouped as **Unclassified** and remain in
the denominator so missing classification does not hide exposure.

The report aggregates duplicate holding names case-insensitively when labels agree;
duplicates with conflicting labels are rejected. It includes:
- Market-value weights per holding, sector and asset class
- Sector/classification coverage (classified market value divided by total value)
- HHI concentration on a 0–10,000 scale, including the Unclassified bucket
- Effective exposure counts (inverse sum of squared weights)
- Transparent heuristic warnings (single holding ≥40%, classified sector ≥60%,
  classified asset class ≥80%, fewer than five unique holdings, or classification
  coverage below 80%)

Labels are user-entered and not verified against a security master. These
thresholds are educational diagnostics, not investment recommendations. Zero-value
portfolios return zero weights and an explicit warning.

Example request:

```json
{
  "assets": [
    {"name": "NIFTY ETF", "quantity": 6, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
    {"name": "Bank", "quantity": 3, "current_price": 100, "sector": "Financials", "asset_class": "Equity"},
    {"name": "Cash", "quantity": 1, "current_price": 100, "asset_class": "Cash"}
  ]
}
```

## Optional dependency groups
`requirements-rag.txt` installs the CPU FAISS retrieval stack used by lexical/hybrid retrieval tests.
`requirements-embeddings.txt` adds the Sentence Transformers runtime for Qwen semantic embeddings.
`requirements-ml.txt` is for local model training/inference and may require
CUDA-specific setup. These extras are not needed for the offline API or frontend.

For semantic RAG, the embedding runtime and model weights must be installed/downloaded.
The embedding device defaults to automatic selection: CUDA is used when PyTorch
reports it available; otherwise CPU is selected. Set `FINAI_EMBEDDING_DEVICE=cpu`
to force CPU, or `cuda` to explicitly require CUDA. If the optional embedding
runtime, model, or FAISS index cannot be loaded, the retriever falls back to
FTS5 lexical retrieval when the database and FTS index are present. Responses
label that mode as `lexical_rrf` and include a warning; it is not reported as
hybrid semantic retrieval.

## Optional multilingual concept research endpoint

The concept bottleneck candidate is disabled by default. To expose the local API for experimentation, set the flag in the same PowerShell session used to start the backend, then restart the backend:

```powershell
$env:FINAI_ENABLE_CONCEPT_BOTTLENECK = "1"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```


The endpoint is `POST /api/v1/research/concepts`. Example:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/research/concepts -ContentType "application/json" -Body '{"text":"I do not have debt but interest cost","mode":"multilingual","top_k":8}'
```


It returns explicit concept matches, heuristic scores, polarity tags, and simple rule co-occurrence signals. It does not call an LLM or use model weights. The feature is a research lexicon baseline (English plus selected Tamil/Hindi aliases); it can misinterpret negation, scope, code-switching, and unseen phrasing. It is not personalized advice and remains disabled unless you opt in.


## Verification
```powershell
python -m pytest -q tests/test_api_bootstrap.py tests/test_new_api_routes.py tests/test_route_registration.py tests/test_router_offline.py tests/test_paper_ledger.py tests/test_paper_restore.py tests/test_paper_restore_api.py tests/test_paper_export.py tests/test_request_body_limit.py tests/test_paper_trading.py tests/test_finance_engine.py tests/test_portfolio_engine.py tests/test_portfolio_service.py tests/test_authority_contract.py tests/test_model_gateway.py tests/test_budget_analyzer.py tests/test_budget_api.py tests/test_finance_api_validation.py tests/test_claim_verifier.py tests/test_response_verifier.py
cd frontend
npm run build
```

This branch's CI runs the keyless backend contract set, frontend build, and optional CPU hybrid-retrieval tests. For the retrieval tests, install `requirements-rag.txt` first.
The full offline Python regression workflow runs the remaining deterministic and
mock-based tests with optional model libraries installed. It deliberately excludes
`hf_test.py` (live Hugging Face access), `test_languages.py` (downloads and
generates with the full model), and `llm/test_sarvam_response.py` (loads the
base model and adapter). GPU training and external-provider integration remain
separate validation gates.

For the extended offline suite:

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt -r requirements-rag.txt -r requirements-test-ml.txt
python -m pytest -q --ignore=hf_test.py --ignore=test_languages.py --ignore=llm/test_sarvam_response.py
```

## Build the offline retrieval corpus
The repository includes a compact educational seed corpus so FTS5 retrieval can be
built without downloading external datasets. From the repository root:

```powershell
python scripts/build_rag_index.py
```

The builder also imports optional chunk files under `data/domain_chunks/` when
present; those larger datasets are not included in the repository. With only the
seed corpus, retrieval is limited and uses lexical matching.

To build the optional semantic index, install the retrieval and embedding extras
and download the Qwen model weights:

```powershell
python -m pip install -r requirements-rag.txt -r requirements-embeddings.txt
python scripts/build_rag_faiss.py
```

For CUDA, install a CUDA-enabled PyTorch build compatible with your driver before
installing the embedding runtime. The default device policy is auto; use
`FINAI_EMBEDDING_DEVICE=cpu` to force CPU or `cuda` to require CUDA.

### Refresh only the FTS5 search index

If you have already imported or edited documents in the SQLite database and need
to refresh the search index without deleting or re-importing the corpus, run:

```powershell
python scripts/rebuild_rag_fts.py
```

The command supports a custom database path with `--db <path>` (or the
`FINAI_RAG_DB_PATH` environment variable). It validates that the database contains
the required tables, rebuilds the external-content FTS5 index in a transaction,
and leaves the `documents` rows unchanged. It is safe to run repeatedly. The
normal `build_rag_index.py` command remains a full corpus rebuild workflow and
may delete the existing database after confirmation.

## Optional RAG verification
When the retrieval extras are installed:
```powershell
python -m pip install -r requirements-rag.txt
python -m pytest -q tests/test_hybrid_retriever.py tests/test_hybrid_engine_rag.py tests/test_hybrid_response_integration.py tests/test_hybrid_risk_integration.py
```

## Full offline regression CI

The `FinAI Full Python Regression` workflow runs the keyless unit suites under
`tests/`, `finai/tests/` and `research/semantic_ir/tests/`. It installs CPU-only
PyTorch and optional retrieval/embedding libraries for adapter contract tests,
but does **not** run root-level or `scripts/test_*` model-loading smoke scripts
that may download large checkpoints, require Hugging Face access, or require
CUDA. Those model-load and multilingual generation checks remain manual,
credential/network/GPU-dependent validation gates.

The full regression workflow uploads a JUnit report artifact even on failure.


## Paper-trading per-order notional guard

The local simulator enforces a gross-notional cap on each new simulated order.
The default is **₹100,000 per order**, applying to BUY and SELL gross notional
before fees. The cap is enforced inside the SQLite ledger, so it cannot be
bypassed by calling the API directly. Existing idempotent retries replay the
original order even if the limit is subsequently tightened.

Override the limit in the same PowerShell session used to start the backend:

```powershell
$env:FINAI_PAPER_MAX_ORDER_NOTIONAL = "250000"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set the value to `0` to disable the limit. Unset or blank uses the default.
Values must be finite, non-negative and no greater than ₹1,000,000,000,000;
positive values must round to at least ₹0.01. Invalid configuration raises a
clear error instead of silently removing the limit. Restart the backend after
changing the environment variable because the ledger is cached for the process.

The current per-order and per-symbol limits are returned by the paper-trading
control endpoint and shown in the Paper Trading workspace. The default
per-symbol cap is **₹250,000** in projected gross holdings value at the entered
BUY fill price. Override it with `FINAI_PAPER_MAX_POSITION_NOTIONAL`; set it
to `0` to disable. Both caps are checked by the ledger; the position limit
blocks new BUYs that would exceed it but never blocks SELLs. It does not
revalue holdings with live prices or provide broker risk controls.

## Paper-trading order-entry pause control

The paper-trading simulator includes a persistent order-entry safety switch.
Status is available at `GET /api/v1/paper-trading/control`; set it using
`POST /api/v1/paper-trading/control` with JSON such as
`{"enabled":false,"reason":"Pause for review"}`. Pausing new simulated orders
does not delete positions, cash or history. Pausing requires no confirmation;
resuming requires `{"enabled":true,"confirm":true}` and the UI asks for
confirmation first. The control persists across restarts, account resets and
backup restores. Existing data remains readable and exportable while paused.
This is a local simulator safety control, not a broker-side cancel-all or real
market kill switch.

## Paper-trading backup restore

Export your simulator account before importing. Restore validates the backup schema, timezone-aware order timestamps, order arithmetic, cash and position reconciliation, and replays fills before replacing the ledger in a SQLite transaction. The import route is protected by a streamed 10 MB request-body limit (including requests without a `Content-Length` header) and the validator caps order history at 50,000 entries. Restoring is destructive to the current simulated account, so keep a backup of any data you want to retain. No broker connection or real-money activity is involved.

## Optional directed stress-propagation research API

The directed-DAG propagation prototype is exposed through a separate API and is
**disabled by default**. It uses only the dependency-free research engine; no
market feed, API key, model download, or broker connection is needed.

Enable it in PowerShell for the backend process:

```powershell
$env:FINAI_ENABLE_DAG_STRESS_PROPAGATION = "1"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Endpoint: `POST /api/v1/research/portfolio-risk/propagate`

Example request:

```json
{
  "scenario_name": "Banking cascade example",
  "nodes": [
    {"id": "Bank", "value": 100},
    {"id": "Payments", "value": 100},
    {"id": "Retail", "value": 100}
  ],
  "edges": [
    {"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
    {"source": "Payments", "target": "Retail", "transmission_percent": 50, "relation": "operations"}
  ],
  "direct_shocks": {"Bank": -40}
}
```

The example propagates the supplied `-40%` direct shock to `Payments` (`-20%`)
and then to `Retail` (`-10%`). Values and edge coefficients are hypothetical.
The endpoint returns per-node traces, loss attribution, model description, and
limitations. Invalid graphs (including cycles and unknown node IDs) return HTTP
422. When disabled, it returns HTTP 404 with `FEATURE_DISABLED`.

This is a user-defined, bounded, linear DAG sensitivity prototype. It does not
discover causal relationships, calibrate transmission coefficients, estimate
probabilities, or predict financial contagion. It is not connected to production
chat or investment decisions.


## Optional reverse portfolio stress API

The inverse-stress solver estimates the **market-wide shock required to reach a target portfolio loss**, while holding sector, asset-class, and holding-specific shocks fixed. It uses bounded bisection over the deterministic forward sensitivity engine; the target may be infeasible within the chosen shock bounds.


Enable it for a local research session in PowerShell:


```powershell
$env:FINAI_ENABLE_REVERSE_STRESS = "1"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```


Endpoint: `POST /api/v1/portfolio/reverse-stress-test`. The feature is disabled by default (404 with `FEATURE_DISABLED`); when enabled, `/api/v1/system/capabilities` lists `reverse_stress` in `research_features`.


Example request:

```json
{
  "scenario_name": "Target 30 percent portfolio loss",
  "target_loss_percent": 30,
  "assets": [
    {"name": "Equity", "quantity": 10, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
    {"name": "Debt", "quantity": 5, "current_price": 200, "sector": "Fixed income", "asset_class": "Debt"}
  ],
  "sector_shocks": {"Technology": -10},
  "holding_shocks": {"Equity": -5},
  "market_shock_bounds": [-100, 100]
}
```


The API returns the required market shock, target/achieved values, fixed shocks, solver method, assumptions and limitations. Invalid or unreachable targets return 422. The solver is a scenario sensitivity tool—not a forecast, VaR, calibrated causal model, or systemic-risk prediction. All inputs are hypothetical and user-supplied.

## Optional cyclic-feedback stress research API

The cyclic feedback solver is available through a separate research endpoint and
remains disabled by default. Enable it in the PowerShell session that starts the
backend, then restart the backend:

```powershell
$env:FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION = "1"
```

Endpoint: `POST /api/v1/research/portfolio-risk/cyclic/propagate`

Example request:

```json
{
  "scenario_name": "Bank-payments feedback",
  "nodes": [
    {"id": "Bank", "value": 100},
    {"id": "Payments", "value": 100}
  ],
  "edges": [
    {"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
    {"source": "Payments", "target": "Bank", "transmission_percent": 40, "relation": "settlement"}
  ],
  "direct_shocks": {"Bank": -40},
  "max_iterations": 500,
  "tolerance_percent": 0.000001
}
```

Node values are currency-agnostic baseline amounts. Direct and transmission shocks
are percentages. The solver supports up to 100 nodes and 500 edges, requires
each node's total incoming coefficient to be no greater than 90%, clips final
shocks to -100%/+100%, and returns a convergence trace. It returns HTTP 422
when the graph is invalid or the solver fails to converge.

This is a bounded algebraic sensitivity calculation on user-supplied topology and
coefficients. Cycles represent instantaneous feedback, not time-ordered contagion.
The model does not discover edges, calibrate coefficients, estimate uncertainty,
or predict systemic risk. Keep it research-only. The feature appears in
`GET /api/v1/system/capabilities` only when enabled.

### Research API request-size guard

The cyclic stress endpoint is also protected by a streamed **1 MiB request-body
limit**. Requests with an oversized declared `Content-Length` are rejected before
body reading; chunked requests are checked against the actual streamed bytes. The
guard runs after the mutating-API rate limiter, so rejected oversized payloads
do not bypass request throttling. This limit is separate from the 10 MiB
paper-trading restore limit.


## Optional provenance ranking research API

The provenance metadata experiment is available only when explicitly enabled. In PowerShell before starting the backend:

```powershell
$env:FINAI_ENABLE_PROVENANCE_RESEARCH = "1"
```

Restart the backend. Check `GET /api/v1/system/capabilities` for `provenance_ranking`. Submit `POST /api/v1/research/provenance/rank` with records containing source content, HTTPS URL, title, timezone-aware retrieval timestamp, optional assumed reliability (0–1), optional exact excerpt, and evidence kind. The request is capped at 128 KiB; up to 20 records and 5,000 content characters per record are allowed. See `research/knowledge_substrate/README.md` for a sample payload and tests.



## Experimental persistent evidence ledger

The evidence-provenance research feature can store submitted source text in a
local SQLite database. It is disabled by default; enable it before starting the
backend:

```powershell
$env:FINAI_ENABLE_PROVENANCE_RESEARCH = "1"
# Optional custom database path
$env:FINAI_PROVENANCE_DB_PATH = ".\data\research_provenance.sqlite3"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Endpoints:
- `POST /api/v1/research/provenance/store` — store a batch (1–20 records); identical records are idempotent.
- `GET /api/v1/research/provenance/records?q=keyword&limit=20` — search saved records.
- `GET /api/v1/research/provenance/records/{evidence_id}` — view full stored text and metadata.

Default storage is `data/research_provenance.sqlite3` (ignored by Git). Override
with `FINAI_PROVENANCE_DB_PATH`. Content is plaintext; do not submit secrets,
account details, or sensitive documents. A hash verifies integrity, not source
accuracy. This experiment is not connected to production RAG or financial decisions.
## Optional research: claim-to-evidence checking

The provenance research module has a conservative, keyless claim-check candidate:

- API: `POST /api/v1/research/provenance/check-claims`
- Enable with `FINAI_ENABLE_PROVENANCE_RESEARCH=1`; disabled by default.
- Submit up to 20 claims (each up to 500 characters) and 20 evidence records. Each record includes the source
  text, HTTPS URI, title, retrieval timestamp, and optional exact excerpt. The
  existing provenance validator rejects unsafe metadata and non-matching excerpts.
- Verdicts: `SUPPORTED`, `CONTRADICTED`, `CONFLICTING` (different sources disagree),
  and `INSUFFICIENT`. The method uses conservative lexical overlap, explicit
  numeric/unit matching, and a basic negation check. Identical evidence is
  deduplicated and conflicting duplicate metadata is rejected.
- The checker is research-only: it does not fetch sources, persist evidence,
  perform semantic entailment, or automatically gate RAG answers. A verdict is
  not a factual guarantee; review the source and context. The endpoint shares
  the provenance research 128 KiB request-body limit.

Example request:

```json
{
  "claims": ["The annual interest rate is 8.5%"],
  "records": [
    {
      "content": "The annual interest rate is 8.5 percent for this loan.",
      "source_uri": "https://example.org/rate",
      "source_title": "Example rate reference",
      "retrieved_at": "2026-12-01T12:00:00Z",
      "reliability": 0.8,
      "evidence_kind": "document"
    }
  ]
}
```
- The matcher scores individual sentences instead of whole excerpts and returns the matched/contradicting sentence snippets. If the same source contains both, its verdict is `CONFLICTING`. This reduces (but does not eliminate) cross-sentence false matches.

## Temporal evidence assessment (optional research)

When FINAI_ENABLE_PROVENANCE_RESEARCH=1, the provenance research panel also
exposes a keyless temporal assessment. It separates **publication freshness**
(from published_at) from **explicit validity** (the optional valid_from and
valid_until boundaries). Retrieval time is never substituted for publication
time. Date-only values are interpreted as UTC; date-only valid_until is
inclusive through the end of that day. Timestamps must include a timezone.

API: POST /api/v1/research/provenance/temporal-check

Example payload (indentation form):

    {
      "now": "2026-12-01T12:00:00Z",
      "records": [{
        "label": "Example rule",
        "source_uri": "https://example.org/rule",
        "published_at": "2026-11-15T12:00:00Z",
        "valid_from": "2026-11-01",
        "valid_until": "2026-12-31",
        "freshness_window_days": 90
      }]
    }

Freshness states are FRESH (up to half the window), AGING (up to the window),
STALE (older than the window), FUTURE, and UNKNOWN. Validity states are CURRENT,
NOT_YET_VALID, EXPIRED, and UNSPECIFIED. The freshness score is a linear decay
from 1 to 0 and is not a source-trust or truth probability. Dates are user
supplied; no URL is fetched or authenticated.

## RAG document freshness labels

Hybrid RAG results and chat source cards expose an advisory `temporal` object.
It is computed from the document's `date` field using a default 180-day window:
FRESH (up to 90 days), AGING (90–180 days), STALE (over 180 days), FUTURE,
or UNKNOWN. A linear score decreases from 1 to 0 over that window. All date
metadata is unverified; the system never treats retrieval time as publication
time, and blank/malformed dates are UNKNOWN. The status is displayed alongside
retrieved excerpts and does **not** change RRF ranking or suppress documents.

For a deterministic check of the helper, run:

```powershell
python -m pytest -q tests/test_rag_temporal_metadata.py
```

The retrieval tests also cover temporal fields while confirming that ranking
order remains unchanged:

```powershell
python -m pytest -q tests/test_hybrid_retriever.py tests/test_hybrid_engine_rag.py tests/test_knowledge_search_api.py
```



## Trading Intelligence — keyless technical screen

Open **Trading Intelligence** from the workspace. It accepts user OHLCV candle
JSON or loads an explicitly synthetic 80-candle demo. It compares trend-following,
momentum, mean-reversion and breakout heuristics; reports EMA20/50, RSI14, ATR14,
20-bar momentum and regime diagnostics; and calculates illustrative ATR risk sizing
with an equity-based position cap. Timestamp quality, history length, signal
conflict and user-entered round-trip costs can block with NO_TRADE.

This is not a quote feed or broker. Scores are not calibrated probabilities, the
movement proxy is not a forward expected return, and no orders are created.
Options analytics remain limited to the documented European model; live arbitrage, event-driven feeds and scalping execution remain unavailable or research-only. Pairs now include a calibration-only Engle–Granger residual ADF test and a simplified paired holdout simulator, but remain research-only. The simulator assumes simultaneous two-leg fills and does not verify borrow/locate, margin, market impact or legging risk. See
[Trading Intelligence notes](TRADING_INTELLIGENCE.md).


## Trading Intelligence — keyless technical screen

Open **Trading Intelligence** from the workspace. It accepts user OHLCV candle
JSON or loads an explicitly synthetic 80-candle demo. It compares trend-following,
momentum, mean-reversion and breakout heuristics; reports EMA20/50, RSI14, ATR14,
20-bar momentum and regime diagnostics; and calculates illustrative ATR risk sizing
with an equity-based position cap. Timestamp quality, history length, signal
conflict and user-entered round-trip costs can block with NO_TRADE.

This is not a quote feed or broker. Scores are not calibrated probabilities, the
movement proxy is not a forward expected return, and no orders are created.
Options analytics remain limited to the documented European model; live arbitrage, event-driven feeds and scalping execution remain unavailable or research-only. Pairs now include a calibration-only Engle–Granger residual ADF test and a simplified paired holdout simulator, but remain research-only. The simulator assumes simultaneous two-leg fills and does not verify borrow/locate, margin, market impact or legging risk. See
[Trading Intelligence notes](TRADING_INTELLIGENCE.md).



## Pairs research API

The Trading Intelligence workspace includes a two-leg OLS residual diagnostic. The endpoint is:

POST /api/v1/trading-intelligence/pairs/analyze

Supply leg_a and leg_b, each with a symbol and 60–500 timezone-aware OHLCV candles sharing exactly the same timestamps, plus asset_class, timeframe, calibration_bars, entry_z, exit_z, transaction_cost_bps and slippage_bps. The default UI example is explicitly synthetic. Fees and slippage are per-leg round-trip basis points. The endpoint uses a fixed calibration/holdout split and returns NO_TRADE when its data, mean-reversion, hedge-ratio or cost gates fail. It does not prove cointegration, backtest paired orders, or execute trades.

## Persistent paper-account drawdown guard

The Paper Trading workspace includes a separate, SQLite-persisted portfolio drawdown
guard. Configure it with:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/paper-trading/risk/drawdown-guard -ContentType "application/json" -Body '{"max_drawdown_percent":10}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/paper-trading/mark-to-market -ContentType "application/json" -Body '{"prices":{"ABC":90.50,"XYZ":125.00}}'
```

The mark request must include exactly one positive price for every open paper symbol;
partial or unknown-symbol mark sets are rejected. Marks are simulation inputs and
are never presented as live quotes. The guard maintains a persistent high-water
equity, current marked equity, drawdown percentage, threshold, trigger time and
mark source. When the threshold is reached it latches the account's order-entry
pause: BUYs are blocked while SELLs may reduce existing holdings. A triggered
guard cannot be resumed through the ordinary pause toggle. Close all positions,
then explicitly acknowledge it:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/paper-trading/risk/acknowledge -ContentType "application/json" -Body '{"confirm":true}'
```

Acknowledgement resets the high-water mark to current cash equity and resumes
paper BUY orders. Manual pauses still block both BUY and SELL. Resetting the
simulator clears the guard trigger and drawdown history but preserves a manual
paused state. The drawdown configuration is local to the SQLite database and is
not exported in account backups.

This is a local simulation control only. No automatic market-data feed, scheduled
marking, guaranteed liquidation, or broker kill switch is provided. Stale marks
can hide losses; refresh every open symbol deliberately before relying on the
displayed drawdown. Live brokerage execution remains disabled.


## Persistent paper-account sector and issuer concentration controls

The paper simulator stores optional sector and issuer labels in SQLite and
enforces configurable aggregate exposure caps on new BUY orders.

Configure both limits (percent of projected marked account equity):

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/paper-trading/risk/concentration-limits -ContentType "application/json" -Body '{"max_sector_exposure_percent":35,"max_issuer_exposure_percent":15}'
```

Zero disables that dimension; 100 is effectively uncapped. Defaults are 100/100
for backward compatibility. Limits persist in the local database. If a cap below
100 is enabled, every currently open position must have the relevant metadata
before any new BUY is accepted. Missing classification fails closed for BUYs;
SELLs remain available to reduce holdings. Existing holdings are not forcibly
liquidated when a cap is tightened, and the control response reports current
exposure and any existing breaches.

Attach or complete metadata for a previously traded symbol:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/paper-trading/instruments/metadata -ContentType "application/json" -Body '{"symbol":"ABC","sector":"Technology","issuer":"ABC Holdings"}'
```

New BUY requests may also include optional `sector` and `issuer` fields. These
labels are user supplied and are not verified against an exchange, company
registry, or corporate-action feed. A symbol's classification cannot be changed
while its paper position is open; close it first. This prevents relabeling an
open position to evade an active cap.

The version-3 paper backup includes instrument classifications and concentration
limits. Version-1 and version-2 backups remain importable; older backups contain
no classification metadata, so classify restored open positions before enabling
caps below 100. Concentration calculations use the last simulated fill or
user-supplied mark, not live quotes. This is a local paper-account control, not a
broker-side risk engine.


### Paired statistical-arbitrage backtest

The Pairs Research Lab now includes Run paired holdout backtest. It uses the same synchronized 60–500-candle JSON payload as the pairs diagnostic. A separate checkbox must explicitly assume short borrow availability; the annualized borrow rate is a research input, not a locate or broker quote. Signals are evaluated at candle close and filled at the next open. The endpoint is:

POST /api/v1/trading-intelligence/pairs/backtest

The core install includes statsmodels for the calibration-only Engle–Granger residual ADF gate. Run python -m pytest -q tests/test_trading_pairs.py to verify the pair diagnostic and paired backtest contracts. A p-value below 0.05 is required for any candidate; the simulator remains research-only and does not create orders.

The pairs analyzer requires the pinned statsmodels dependency from `requirements.txt`. If it is missing or its numerical test fails, FinAI returns `NO_TRADE` rather than silently reverting to correlation-only screening. No market-data provider or API key is needed for this local statistical test.


### Pairs universe discovery (research-only)

The Pairs Research Lab accepts either one pair payload for the Engle–Granger diagnostic/backtest or a JSON object with `pairs: [...]` and optional `false_discovery_rate` for batch discovery. Batch discovery supports 2–25 pairs from one asset-class/timeframe/source universe, reports BH and BY adjusted p-values, and gates candidates on BY at the requested q-level (default 0.05). The pair universe should be fixed before inspecting results; this correction does not remove post-hoc selection bias. No orders or live feeds are created.
