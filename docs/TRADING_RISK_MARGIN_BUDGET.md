# Caller-supplied margin-aware candidate sizing

## Scope

The standalone `POST /api/v1/trading-intelligence/portfolio/risk-budget` allocator can optionally constrain candidates with an estimated initial-margin budget. This supplements (it does not replace) the shared stop-risk and new-notional limits.

- Supply `available_margin_amount` at request level.
- Supply `initial_margin_per_unit` for each margin-bearing candidate.
- The allocator shares the supplied amount across candidates in descending net-edge order and rounds quantities down to each caller-supplied `quantity_step`.
- If a candidate supplies `initial_margin_per_unit` without a request-level `available_margin_amount`, the request is rejected.
- Responses expose `estimated_initial_margin`, `available_margin_budget` and `remaining_margin_budget`; a candidate that cannot fit one quantity step receives `NO_TRADE / AVAILABLE_MARGIN_EXHAUSTED`.

## Important limitations

These are user/provider-supplied assumptions, not venue-sourced margin requirements. No exchange contract master, intraday/overnight span margin, portfolio offsets, options strategy margin, maintenance-margin liquidation, collateral haircuts, currency conversion or margin-call simulation is implemented here. A candidate without `initial_margin_per_unit` is not constrained by this margin budget. Do not use this as a broker pre-trade check. Live brokerage remains disabled.

## Evidence

Unit regressions cover shared-budget exhaustion, ranking, missing-budget rejection and invalid/non-finite values in `tests/test_trading_risk_budget.py`. The endpoint uses the strict Pydantic candidate/request schemas in `app/trading_intelligence_api.py`. Exact-head CI is required before treating this tranche as tested; no exchange validation is implied.


## Explicit margin-required declaration

A candidate may set `margin_required: true` when the instrument/strategy requires margin. In that case both `initial_margin_per_unit` and request-level `available_margin_amount` are mandatory; otherwise the allocator rejects the request instead of treating missing margin data as unconstrained. Cash instruments may leave the flag false. This is a caller declaration, not automatic instrument classification: incorrect metadata can still produce an unsafe estimate. The strict API schema accepts a boolean only. Regression tests cover both missing-input failure modes and schema typing.


## Optional existing-plus-new gross exposure ceiling

Set `max_total_exposure_percent` to cap existing and newly allocated gross notional as a percentage of account equity. The allocator requires explicit `existing_exposure_amount`; the API may derive it from a caller-supplied `open_positions` snapshot using quantity × average cost × caller-supplied multiplier. New candidates share only remaining headroom after existing exposure and the separate new-notional cap. Quantity steps round down. If no step fits, the result is `NO_TRADE / AGGREGATE_GROSS_EXPOSURE_CAP_EXHAUSTED`.

The cap is opt-in and never assumes unknown holdings are zero. The holdings snapshot and multipliers are caller-supplied, potentially stale or incomplete; they are not fetched from or authenticated against a broker or the paper ledger. Gross notional is not delta-adjusted exposure, beta, VaR, correlation, sector/issuer concentration or exchange margin. It is not a broker pre-trade check.



## Group exposure derived from classified open-position snapshots

When a request supplies `open_positions` and enables
`max_group_exposure_percent`, each open position must now include an
`exposure_group` label. The API derives existing group gross notional as
quantity × fee-inclusive average cost × caller-supplied multiplier, normalizes
group labels to uppercase, and aggregates repeated labels. It uses that
derived snapshot rather than assuming missing groups have zero exposure.

If the caller also supplies `existing_group_exposure_amounts`, it must match
the derived groups and amounts within ₹0.01; mismatches are rejected. An
unclassified position blocks group-capped allocation. This makes the
existing-position and new-candidate group budgets intersect in the same
request.

This remains only as trustworthy as the supplied open-position snapshot and
group classification. It does not infer issuer/sector membership, map
multiple group dimensions simultaneously, authenticate holdings, or protect
against concurrent orders. For a multi-dimension portfolio limit, submit a
separate explicitly classified risk check for each dimension or use a future
atomic portfolio ledger integration. It is not a broker pre-trade control.


## Strict all-candidate margin metadata mode

Set request-level `require_margin_metadata: true` when the candidate batch may
contain futures, options or other instruments that require margin. The allocator
then requires both a shared `available_margin_amount` and a positive
`initial_margin_per_unit` for **every** candidate. A candidate cannot silently
escape the margin budget merely by omitting its estimate. If the flag is false,
the prior opt-in behavior remains backward compatible; candidates without
margin metadata remain unconstrained by this estimate.

This is still a fail-closed completeness check over caller-supplied estimates,
not a venue rules engine. It does not fetch span/portfolio margin, maintenance
margin, collateral haircuts, expiry/assignment effects or intraday changes.
The caller must obtain and timestamp estimates from an authoritative provider
before relying on them. No live order is submitted.


## Strict kill-switch request typing

The portfolio risk-budget API and deterministic domain allocator both accept `kill_switch_active` as an actual boolean only. Strings such as `"false"`/`"yes"`, integers and null are rejected instead of being coerced or interpreted by Python truthiness. Regression tests cover invalid scalar types and explicit boolean acceptance at both boundaries. This is input-contract hardening, not a persistent ledger kill switch or broker control.


## Kill-switch input contract

The deterministic allocator validates `kill_switch_active` as an actual JSON/Python boolean before evaluating candidates. It rejects strings (including `"false"`), integers, and null rather than relying on Python truthiness. `true` halts candidate sizing; `false` leaves other risk gates in force. The API schema and domain allocator both enforce this contract so direct internal callers cannot bypass the stricter HTTP boundary. This remains a paper-sizing decision; it does not send broker orders.

## Numeric input type safety

The domain allocator rejects Python booleans anywhere a numeric financial value is expected. This is intentional because bool subclasses int in Python and float(True) evaluates to 1.0; silently accepting a JSON boolean as equity, price, multiplier, quantity step, edge, cost or confidence could produce a plausible but invalid sizing result. API schema validation is not the only boundary: direct Python callers receive the same fail-closed behavior. Numeric strings remain accepted by the domain helper for backwards compatibility; public API requests should use JSON numbers. This guard does not validate exchange contract metadata or authenticate caller-supplied values.


## Tick-size validation precision correction (Dec 15, 2026)

The risk-budget allocator validates entry and stop prices against the caller-supplied tick size using decimal-string arithmetic (Decimal(str(price)) % Decimal(str(tick_size))). It deliberately avoids a tolerance proportional to the number of ticks: that tolerance grows with price and can accept materially off-tick values for very high-notional instruments. Regression coverage includes a half-tick stop near the maximum supported price and exact decimal increments such as 0.3 on a 0.1 tick. This validates arithmetic against supplied metadata only; it does not authenticate an exchange instrument master or establish that the supplied tick size is correct.


## Paper risk-preview candidate freshness gate (Dec 19, 2026)

The paper-ledger risk-budget preview can now opt into strict candidate freshness by setting `require_freshness_metadata: true`. Each candidate must include a timezone-aware ISO-8601 `observed_at` timestamp; the existing allocator rejects missing, stale and materially future-dated observations with `NO_TRADE`. Candidate `data_status` and `max_data_age_seconds` are forwarded to the shared deterministic allocator.

The flag defaults to false for backwards compatibility, so existing clients are not silently broken. This is a caller-supplied timestamp/quality assertion, not authenticated feed provenance, exchange sequence validation or proof that the data is correct. The preview remains non-reserving and creates zero orders; it does not close the atomic preview-to-order gap. Do not use this as a live broker pre-trade check.

Regression coverage verifies strict missing-timestamp rejection, stale-data abstention, a fresh timestamp remaining eligible for paper sizing, and invalid policy/naive timestamp rejection.
