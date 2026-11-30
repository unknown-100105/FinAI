# Local FinAI setup (offline-first demo)

## Requirements
- Python 3.11+
- Node.js 20+
- Git

## One-command Windows launch\nFrom the repository root in PowerShell:\n\n```powershell\npowershell -ExecutionPolicy Bypass -File .\\scripts\\start-finai.ps1\n```\nThe script installs core dependencies when needed, starts the backend and frontend on loopback, and opens the frontend. If a local API/frontend is already healthy it reuses it; conflicting ports are reported. This launcher has a Windows parser check in CI but still needs a real Windows runtime smoke test.\n\n## Start the backend manually
From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to explore the API. Health check: http://127.0.0.1:8000/health

## Start the frontend
In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. If the backend is hosted elsewhere, create
`frontend/.env.local` with `VITE_API_BASE_URL=http://your-host:8000`.

## Keyless functionality
- Chat provides small offline knowledge cards and routes EMI/SIP/compound-interest
  requests to deterministic calculators.
- EMI, SIP, compound-interest, monthly budget analysis and portfolio endpoints are deterministic.
- Paper trading uses a persistent SQLite ledger with simulated cash, fills, fees, holdings, and order history. It does not connect to a broker.
- Market and crypto endpoints return `PROVIDER_UNCONFIGURED` and empty data until
  real providers are configured. They never label demo data as live.
- The model registry describes registered model candidates; actual local model
  downloads and live provider readiness are not guaranteed.
- No real bank accounts, card operations, payments or trade execution are exposed
  by this demo API.

## Monthly budget analysis\n`POST /api/v1/finance/budget` accepts `monthly_income`, an optional `monthly_savings_goal`, and a `monthly_expenses` object with categories (`housing`, `utilities`, `groceries`, `transport`, `healthcare`, `insurance`, `debt_payments`, `education`, `entertainment`, `subscriptions`, `other`). It returns cash-flow surplus/deficit, expense and savings ratios, essential/discretionary totals, debt-to-income, a category breakdown and transparent heuristic insights. All inputs are user-supplied; no data is saved. The budgeting thresholds are guidelines, not personalized advice.\n\n## Optional dependency groups
`requirements-rag.txt` installs the CPU FAISS retrieval stack.
`requirements-ml.txt` is for local model training/inference and may require
CUDA-specific setup. These extras are not needed for the offline API or frontend.

## Verification
```powershell
python -m pytest -q tests/test_api_bootstrap.py tests/test_new_api_routes.py tests/test_route_registration.py tests/test_router_offline.py tests/test_paper_ledger.py tests/test_paper_trading.py tests/test_finance_engine.py tests/test_portfolio_engine.py tests/test_portfolio_service.py tests/test_authority_contract.py tests/test_model_gateway.py tests/test_budget_analyzer.py tests/test_budget_api.py tests/test_finance_api_validation.py tests/test_claim_verifier.py tests/test_response_verifier.py
cd frontend
npm run build
```

This branch's CI runs the keyless backend contract set, frontend build, and optional CPU hybrid-retrieval tests. For the retrieval tests, install `requirements-rag.txt` first.
The complete legacy test suite, model downloads, GPU training and external-provider
integrations are still separate validation gates.

## Optional RAG verification
When the retrieval extras are installed:
```powershell
python -m pip install -r requirements-rag.txt
python -m pytest -q tests/test_hybrid_retriever.py tests/test_hybrid_engine_rag.py tests/test_hybrid_response_integration.py tests/test_hybrid_risk_integration.py
```
