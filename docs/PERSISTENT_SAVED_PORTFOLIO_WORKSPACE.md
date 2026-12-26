# Persistent saved Portfolio workspace

## Purpose

The Portfolio tab now includes a persistent, manually maintained holdings workspace backed by the existing SQLite API at `/api/v1/portfolio/workspace/holdings`.

## User workflow

- List saved holdings when the workspace mounts and on explicit refresh.
- Create a holding with asset/ticker, quantity, manually supplied price, optional total cost basis, sector and asset-class labels.
- Edit an existing holding and save the replacement values.
- Delete an individual holding after an explicit browser confirmation.
- Calculate displayed market value as quantity multiplied by the manually entered price.

The component uses the existing typed API client methods. It does not write to the separate paper-trading ledger.

## Trust and safety boundaries

- Every price is labelled as manual/user supplied; the API response states `live_price: false`.
- The workspace does not connect to a broker, exchange, bank or market-data provider.
- A displayed market value is arithmetic over user-supplied values, not a live valuation.
- Sector and asset-class labels are user supplied and are not verified classifications.
- Deleting a saved holding does not clear paper-trading positions or order history.
- No hosted inference, API key, paid service or model download is required.

## Verification status

- Backend SQLite CRUD and API validation are covered by `tests/test_portfolio_workspace_api.py` and `tests/test_portfolio_workspace_store.py`.
- The React component is integrated into the Portfolio tab and uses the existing API client contracts.
- The frontend package currently has a TypeScript/Vite production build but no dedicated component-test runner. Do not describe this UI as component-test verified until such a test is added or a browser-level test is executed.
- Exact-head CI must be checked against the commit containing the UI integration; prior backend API tests do not verify this new React component.
- Actual Windows browser/runtime interaction remains for the user's local test pass.

## Files

- `frontend/src/components/SavedPortfolioWorkspace.tsx`
- `frontend/src/components/SavedPortfolioWorkspace.css`
- `frontend/src/App.tsx`
- `frontend/src/api/client.ts` (typed client methods added in the preceding commit)
- `app/portfolio_workspace_api.py`
- `portfolio/workspace_store.py`


## Dec 17 — deterministic manual valuation and allocation summary

The workspace now exposes `GET /api/v1/portfolio/workspace/summary` and renders the result above the holdings table.

- Reports manually valued market total and asset-class/sector allocation using quantity × user-entered price.
- Reports total known cost basis and unrealized P&L only for holdings with a supplied total cost basis. It exposes cost-basis coverage and never substitutes zero P&L for missing cost basis.
- Explicitly labels INR as an assumption; no FX conversion, live quote, broker reconciliation, taxes, fees, corporate actions, derivatives margin or financing are included.
- Backend implementation: `portfolio/workspace_analytics.py`; API integration: `app/portfolio_workspace_api.py`; React client/UI: `frontend/src/api/client.ts`, `SavedPortfolioWorkspace.tsx` and its CSS.
- Regression coverage: `tests/test_portfolio_workspace_analytics.py` includes partial cost-basis coverage, empty portfolio, boolean/non-finite rejection and API integration.
- Status: implementation and test cases committed. Exact-head CI is pending; the GitHub Actions result must be checked before marking this tranche verified. No local Windows/browser execution is claimed.


## Dec 17 — aggregate numeric overflow guard

The summary rejects an aggregate that exceeds the finite floating-point range even when each individual holding is finite. This applies to total market value, known cost basis, known-basis market value, P&L, return percentage and per-class/sector allocation totals. The API must not emit Infinity/NaN or misleading allocation percentages after valid-looking rows overflow during aggregation. Regression cases are in `tests/test_portfolio_workspace_analytics.py`.

 
## Dec 17 — transparent label-concentration diagnostics

The saved Portfolio summary now includes Herfindahl-Hirschman concentration diagnostics separately for user-entered asset-class and sector labels. HHI is the sum of squared allocation shares (0–1); effective group count is its reciprocal and is null for empty/zero-allocation groupings. The largest label/allocation is also exposed. Unclassified holdings remain an explicit group.

These diagnostics are descriptive only: they are not correlation-adjusted risk, issuer look-through, factor exposure or an order gate. Labels and valuations remain user supplied and INR-assumed. Regression coverage checks an 80/20 split (HHI 0.68), effective group count and empty-state null semantics.
