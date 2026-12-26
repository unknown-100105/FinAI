# Clone, run and verify FinAI on Windows 11

This guide is for the review branch `work/finai-completion-research`. It does not merge the draft PR or change `main`.

## 1. Prerequisites

Install:
- Git for Windows
- Python 3.11 or newer (the project setup currently documents 3.11+)
- Node.js 20 LTS or newer, including npm
- Visual Studio Code (optional)

Open a fresh PowerShell window and check:

```powershell
git --version
py -3.11 --version
node --version
npm --version
```

If `py -3.11` is unavailable, install Python 3.11 and enable the Python Launcher during setup. Do not use the older Python 3.10 environment for this checkout unless the dependency set is explicitly validated against it.

## 2. Clone the exact working branch

Choose a folder where you keep projects, then run:

```powershell
cd $HOME\source
git clone --branch work/finai-completion-research --single-branch https://github.com/unknown-100105/FinAI.git
cd FinAI
git status --short --branch
git log -1 --oneline
```

The branch should report `work/finai-completion-research`. The clone is a local copy of the branch; it does not merge PR #27. Keep your local experiments on this branch or create a separate test branch before editing.

To refresh later without overwriting local edits:

```powershell
git status --short
git pull --ff-only origin work/finai-completion-research
```

If `git status` shows modified files, commit or back them up before pulling.

## 3. Start the application

From the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-finai.ps1
```

The launcher creates/uses the Python environment, installs backend dependencies when needed, starts the API and Vite frontend on loopback, and opens the app. Keep that terminal open while using FinAI.

Open:
- UI: http://127.0.0.1:5173
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

If the launcher reports a port conflict, close the older FinAI process or use the manual procedure below. Do not start a second copy against the same SQLite paper-trading database.

## 4. Manual start (if the launcher fails)

Backend terminal, from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
cd frontend
npm install
npm run dev
```

## 5. Run verification

After starting the backend and frontend in their separate terminals, run the
read-only local smoke checker from a third PowerShell terminal:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\verify-finai-local.ps1
```

It checks backend health, API identity, model taxonomy, deterministic AMIO
and model-selection routes, and the frontend HTTP response. It does not submit
orders or mutate the local paper-trading ledger.

To also run the focused model/API tests and rebuild the frontend:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\verify-finai-local.ps1 -RunFocusedTests -BuildFrontend
```

The script returns a non-zero exit code if any requested check fails.

Backend tests, from the repository root with `.venv` activated:

```powershell
python -m pytest -q
```

Frontend checks:

```powershell
cd frontend
npm run build
```

The repository also contains a broader PowerShell verifier. Run it only after reviewing its script and ensuring the app's local test data can be safely recreated:

```powershell
cd ..
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify-finai-all.ps1
```

Record the branch and exact commit tested:

```powershell
git rev-parse HEAD
git status --short --branch
```

## 6. What works without keys and what does not

The default path is keyless: deterministic finance calculations, local knowledge/retrieval where its corpus is present, caller-supplied or clearly synthetic Trading Intelligence inputs, and SQLite paper simulation. Paper trading is simulated only.

Live quotes, real-time arbitrage, news/event context, external hosted inference and brokerage execution are not guaranteed by a fresh clone. Provider-dependent capabilities should report unavailable/unconfigured rather than inventing data. Do not add API keys to source files or commit `.env` files. Live brokerage is not enabled by this guide.

## 7. Troubleshooting

- **Python version mismatch:** install Python 3.11+ and recreate `.venv`; do not reuse a virtual environment created by another Python version.
- **npm command fails:** install Node.js 20+, reopen PowerShell, then verify `node --version` and `npm --version`.
- **PowerShell blocks scripts:** use the process-scoped `-ExecutionPolicy Bypass` command above; do not change machine-wide execution policy.
- **Port 8000/5173 already in use:** identify and stop only the stale FinAI process; avoid terminating unrelated applications.
- **Dependency installation fails:** retain the complete error output and Python/Node versions; do not silently skip failing packages.
- **Hosted CI is green but local behavior differs:** report the exact `git rev-parse HEAD`, command, full traceback/build output and Windows version.

This document is a setup guide, not a claim that Windows runtime testing has already passed. The owner should run the commands locally and share the first failing output for targeted fixes.
