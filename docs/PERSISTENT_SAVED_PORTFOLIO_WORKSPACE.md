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
