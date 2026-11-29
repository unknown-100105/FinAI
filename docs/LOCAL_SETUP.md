# Local FinAI setup (offline-first demo)

## Requirements
- Python 3.11+
- Node.js 20+
- Git

## Start the backend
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
- EMI, SIP, compound-interest and portfolio analysis endpoints are deterministic.
- Paper trading uses a persistent SQLite ledger with simulated cash, fills, fees, holdings, and order history. It does not connect to a broker.
- Market and crypto endpoints return `PROVIDER_UNCONFIGURED` and empty data until
  real providers are configured. They never label demo data as live.
- The model registry describes registered model candidates; actual local model
  downloads and live provider readiness are not guaranteed.
- No real bank accounts, card operations, payments or trade execution are exposed
  by this demo API.

## Optional dependency groups
`requirements-rag.txt` installs the CPU FAISS retrieval stack.
`requirements-ml.txt` is for local model training/inference and may require
CUDA-specific setup. These extras are not needed for the offline API or frontend.

## Verification
```powershell
python -m pytest -q tests/test_api_bootstrap.py tests/test_new_api_routes.py tests/test_route_registration.py tests/test_router_offline.py tests/test_paper_ledger.py tests/test_paper_trading.py tests/test_finance_engine.py tests/test_portfolio_engine.py tests/test_portfolio_service.py tests/test_authority_contract.py tests/test_model_gateway.py
cd frontend
npm run build
```

This branch's CI runs the same keyless backend contract set and frontend build.
The complete legacy test suite, model downloads, GPU training and external-provider
integrations are still separate validation gates.
