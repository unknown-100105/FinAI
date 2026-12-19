
## Dec 16 — local-model probe verifies actual completion

- The opt-in `GET /api/v1/system/local-model-status?probe=true` now checks both `GET /v1/models` and a minimal `POST /v1/chat/completions` request to the configured literal loopback IP.
- The completion probe uses a fixed, non-sensitive prompt; it does not send the user's question, retrieved knowledge or account information. The response text is not returned to the browser.
- `READY` now requires a matching model ID and a non-empty completion. Separate states distinguish model-not-listed, completion-unavailable, and invalid completion responses.
- Added mocked tests for successful inference, missing model ID, completion HTTP failure, response non-disclosure, and continued redirect/proxy restrictions.
- This is an availability smoke test only. It does not benchmark answer quality, financial accuracy, language coverage or latency under sustained load.

## Dec 16 — truthful capability readiness and local-model redirect hardening

- The `/api/v1/system/readiness` endpoint is integrated into the Overview workspace. It reports finance-calculator, chat/local-model, knowledge-database, market-data, trading-input, paper-simulation, broker-execution and hosted-inference states separately from `/health`.
- The optional local OpenAI-compatible model adapter now accepts literal loopback IPs only (`127.0.0.1` or `::1`); hostnames are rejected to avoid relying on local DNS/hosts-file resolution.
- Redirect following is disabled for both model-list probes and chat-completion requests, and system proxy settings are bypassed for these loopback calls. A local server cannot redirect the user's prompt or retrieved evidence to another host.
- Regression tests cover hostname rejection, redirect-handler behavior and ensuring requests install the redirect blocker. Expanded readiness API assertions for disabled/unconfigured capabilities.
- Exact-head CI must pass before this tranche is marked verified. Windows browser/runtime acceptance remains separate.
- This does not create a model server, download weights, connect live market feeds or enable hosted inference/brokerage. No API keys, paid services or live orders are introduced.




## Dec 11 — grouped realized-path attribution reconciliation

- The realized closed-trade attribution primitive now reports per-group realized path drawdown, maximum consecutive net-loss count, ending cumulative realized P&L and explicit `INPUT_SEQUENCE` ordering for symbol, strategy and side groupings.
- The grouping calculation preserves each group's relative input order. Chronological interpretation requires chronologically ordered input trades; the output is not account-equity or portfolio-NAV drawdown, group drawdowns are not additive, and open positions/cash flows/financing remain excluded.
- Implementation and tests are present in `trading_intelligence/attribution.py` and the attribution regression suite; the contract and limitations are documented in `docs/TRADING_INTELLIGENCE.md`.
- **Verification status:** committed. The current exact branch head was not available from the repository search response in this run, and no exact-head CI evidence was independently recovered for this latest grouped-path tranche. Do not mark it CI-verified based on earlier green runs. No local execution or Windows runtime verification is claimed.
- This is descriptive realized accounting, not causal strategy attribution, a risk-limit input, forecast or evidence of trading edge.

## Dec 12 — concurrent paper stop-risk reservation regression

- Added a two-connection SQLite race test proving that two simultaneous BUY requests cannot both consume the same persisted aggregate stop-risk budget.
- Each candidate adds INR 60.10 stop risk after fee-inclusive entry basis; with a INR 100 budget exactly one BUY may commit. The other transaction must roll back, leaving one open protected position and one order.
- This exercises the existing BEGIN IMMEDIATE transaction boundary across independent ledger instances; it does not introduce a process-local lock or claim broker execution safety.
- Commit: 44d7b4107640761747639dc88407210fa6294dbe. Exact-head CI is pending; test is committed but not yet CI-verified.
- Boundaries: paper-only, long-only stop-risk model; no gap/slippage/borrow/margin/FX treatment, authenticated instrument metadata or live broker path.


## Dec 12 — concurrent paper stop-risk reservation exact-head CI

The concurrent BUY regression commit `44d7b4107640761747639dc88407210fa6294dbe` is now verified by GitHub Actions on both push and pull_request events:

- Push Core Validation: [#2254](https://github.com/unknown-100105/FinAI/actions/runs/48859555287) — success.
- Push Full Python Regression: [#2091](https://github.com/unknown-100105/FinAI/actions/runs/48859555922) — success.
- Push Knowledge Substrate: [#1924](https://github.com/unknown-100105/FinAI/actions/runs/48859555275) — success.
- PR Core Validation: [#2255](https://github.com/unknown-100105/FinAI/actions/runs/48859563414) — success.
- PR Full Python Regression: [#2092](https://github.com/unknown-100105/FinAI/actions/runs/48859563477) — success.
- PR Knowledge Substrate: [#1925](https://github.com/unknown-100105/FinAI/actions/runs/48859563415), Research Schema: [#1225](https://github.com/unknown-100105/FinAI/actions/runs/48859563543), Concept Bottleneck: [#916](https://github.com/unknown-100105/FinAI/actions/runs/48859563427), and Agent Skills Validation: [#62](https://github.com/unknown-100105/FinAI/actions/runs/48859563438) — all success.

This verifies the concurrency regression on that exact code commit. It does not establish real broker concurrency safety or Windows interactive runtime verification. The paper ledger remains simulation-only; live brokerage stays disabled.


## Dec 12 — backtest future-data leakage regression

- Added a parameterized prefix-invariance regression for all four implemented OHLC strategy rules (trend following, momentum, mean reversion, breakout).
- The test holds the first 65 bars fixed, radically perturbs only the unseen suffix, and asserts that every trade entry before the boundary retains the same timestamp, side and entry price. This guards against accidental look-ahead in entry decisions; it is not a proof of all backtest correctness or a substitute for independent holdout/robustness work.
- Code/test commit: 7bc82ac1c26e85a498ae084de3850391eae8fc67.
- GitHub Actions push and pull_request workflow lookups initially returned no runs for this exact SHA. Treat this tranche as committed and pending CI, not verified. No local test run or Windows runtime check is claimed.
- Existing boundaries remain: caller-supplied OHLC only; no point-in-time survivorship-safe universe, corporate actions, reliable live feeds, exchange contract/margin/settlement integration, or live broker execution.


## Dec 12 exact-head CI — backtest prefix-invariance regression

The parameterized prefix-invariance test commit `7bc82ac1c26e85a498ae084de3850391eae8fc67` is verified by GitHub Actions on both push and pull_request events:

- Push Core Validation #2261 — success.
- Push Full Python Regression #2098 — success.
- Push Knowledge Substrate #1931 — success.
- PR Core Validation #2262 — success.
- PR Full Python Regression #2099 — success.
- PR Knowledge Substrate #1932, Research Schema #1228, Concept Bottleneck #919, Agent Skills Validation #65 — all success.

This verifies the prefix-invariance regression on the exact code commit. It checks pre-cutoff trade entry timestamp/side/price invariance for the four implemented OHLC strategies when only the unseen suffix changes. It is a targeted leakage regression, not a proof of full backtest correctness, survivorship-bias control, execution realism or robust out-of-sample edge. No local test or Windows runtime execution is claimed.


## Dec 12 — correlation screening freshness fail-closed gate

- `POST /api/v1/trading-intelligence/portfolio/correlation-guard` now requires a timezone-aware observation timestamp for a tradeable `SCREENED` result. Missing timestamps, stale estimates (default maximum age 300 seconds), and timestamps more than 30 seconds in the future return `NO_TRADE` with `CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED`.
- The request schema bounds the age threshold to 24 hours and rejects boolean coercion. Responses expose freshness status, observed timestamp, computed age, `orders_created: 0` and `live_execution: false`.
- Implementation commit: `2a52de7d435c3afdda16e981de83e162aa03a463`; regression commits: `a789f04e0f58937aa8a9b189301367e82103aa27` and `bb006aa029ef812d9b44c147886ad07959236ce5`; documentation commit: `892fbb966653dbe76752b9330e1e547d6921f3c4`.
- **Status:** implemented and regression cases committed; exact-head CI pending. No local test run or Windows runtime check is claimed.
- **Boundary:** caller timestamps remain forgeable; this does not authenticate feed provenance, validate estimation lookback/sample quality, or atomically combine the correlation screen with existing holdings and order reservation. The guard is a research/risk screening endpoint, not order authorization.


## Dec 12 — correlation freshness abstention propagated to pair rows

- The correlation guard previously set aggregate `status=NO_TRADE` when observations were missing/stale/future, while nested pair rows could still say `WITHIN_LIMIT`. This was an ambiguous mixed decision surface.
- The API now propagates the freshness abstention to every nested pair: `decision=NO_TRADE` plus `gate_reason=CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED`.
- Regression coverage asserts aggregate and pair-level decisions for missing, stale and future observations.
- Commits: API `34a432874c6d071c714670ac4e2870c4e168c6d6`; tests `d159d5a5a6e5683156ed60748d60245e38c4e0a1`; documentation `8564b19b006cc05ec75033b26391f411944cd432`.
- Exact-head verification: workflows have been triggered for the code/test commit `d159d5a5a6e5683156ed60748d60245e38c4e0a1`; at the latest lookup they were queued/in progress, not passed. The previous head `d6d67edc47e45a0ac97ee835312555058ab295de` had Core Validation and Full Python Regression failures. Job summaries identified backend-keyless and full-python-suite failures, but detailed traceback/test names were not available in this lookup. Do not mark this tranche verified until new exact-head CI is green and the earlier failure cause is understood.
- No local tests or Windows runtime checks are claimed. This remains a screening-only endpoint; caller timestamps are not authenticated feed provenance and it is not an atomic order authorization gate.


## Dec 12 — correlation timestamp validation CI correction

- Exact-head Actions on `a7aa1bac4ac5c49c36edc7e56c5a4fb0b9f5ff00` exposed one shared regression in Core Validation and Full Python Regression: the schema's 20-character minimum rejected a syntactically ISO-like naive timestamp before the domain validator could return the intended timezone-aware error.
- Corrected `CorrelationGuardRequest.observed_at` minimum length to 19 so `2026-12-12T00:00:00` reaches the explicit timezone validation; malformed/naive values remain non-actionable and fail closed.
- Fix commit: `682248d9581f7b2a4e33571c51a5e5ce1006e4a8`. Exact-head CI has been triggered; results are pending and must be checked before marking verified.
- The prior failing head had 1,365 passed/1 failed in Full Python Regression and 997 passed/1 failed in Core's offline API suite; both failures were the same test/schema interaction. Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills workflows passed on the prior head.


## Dec 12 exact-head CI — correlation timestamp validator correction

- Code commit: `4d27cff278a81de6fd18f9479614fbf63b632d8b` — `CorrelationGuardRequest.observed_at` now accepts the 19-character ISO local datetime form at schema parsing, allowing the explicit domain validator to reject naive timestamps with the intended timezone-aware error. Malformed values remain invalid; this does not make caller timestamps trusted.
- Exact commit push workflows all completed successfully:
  - Core Validation #2290 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977725)
  - Full Python Regression #2127 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977665)
  - Knowledge Substrate #1960 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977732)
- Exact commit pull_request workflows all completed successfully:
  - Core Validation #2290 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977725)
  - Full Python Regression #2127 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977665)
  - Knowledge Substrate #1960 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977732)
  - Research Schema #1242 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977679)
  - Concept Bottleneck #933 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977685)
  - Agent Skills Validation #79 — [success](https://github.com/unknown-100105/FinAI/actions/runs/48925977672)
- Status: this one-line schema correction is verified by exact-SHA CI. It does not verify unrelated later branch changes or establish authenticated market-data provenance, exchange metadata, live execution, or Windows runtime behavior.
- Keep PR #27 draft/open/unmerged; keep `main` untouched. No live orders, provider credentials, paid services or billing.


## Dec 12 — risk-budget timestamp schema/domain validation alignment

- `RiskBudgetCandidate.observed_at` now accepts the 19-character ISO local-datetime shape at Pydantic schema parsing, matching the correlation-guard correction. A naive timestamp is then rejected by the domain validator with the explicit timezone-aware ISO-8601 error rather than being intercepted by a length error.
- Implementation commit: `7a76e1caa3f68435240720efa1d556e679b24bce`.
- Regression commit: `017f23bfe467095389836d06c7feb8d47ad57440`.
- Exact-head Actions lookups for push and pull_request currently returned no runs. The change is committed but **not yet CI-verified**; no local test run is claimed.
- This is validation-path consistency only. Caller-provided timestamps remain unauthenticated and do not prove feed provenance, exchange sequence, clock synchronization or market-session validity.


## Dec 12 — reject boolean coercion in risk-budget API

- Hardened both RiskBudgetCandidate and PortfolioRiskBudgetRequest against Pydantic's permissive boolean-to-float coercion. A JSON true can otherwise become numeric 1.0, potentially changing equity, risk percentage, prices, multipliers, confidence, edge, costs, margin or freshness limits.
- Added pre-validation guards for all candidate-level numeric sizing inputs and portfolio-level numeric risk controls. Boolean values now fail schema validation before any sizing calculation runs; actual numeric zero/one remain valid where their field bounds allow them.
- Added parameterized regression coverage for 14 candidate numeric fields and 13 portfolio-level numeric fields.
- Implementation commits: API candidate guard 3a8b8ec558293bc87a08dcc8fa86076caefbda88; portfolio guard 3eeba43e9630855f34f5180f55d632c468bfbdfe. Test commits: a86bcbf526b6ba36e02157920268682157ccf5b5 and 48adf215aa3f01d4d4ab5e450901db30ff73543b.
- Verification pending: exact-head push and pull_request workflow lookups currently return no runs for 48adf215aa3f01d4d4ab5e450901db30ff73543b. No local test run is claimed. Prior green CI for timestamp validation does not verify these later changes.
- Scope boundary: this rejects ambiguous JSON types; it does not authenticate market data, validate exchange contract metadata, calibrate confidence, or submit/authorize orders. Paper-only sizing remains disabled for live execution.


## Dec 12 — atomic stop-budget status snapshot

- `stop_risk_budget_status()` now reads the configured aggregate limit and all persisted open-position stop-risk inputs inside one SQLite read transaction. Previously it read the budget on one connection and delegated position aggregation to a second connection, allowing a concurrent order/configuration change to produce a mixed-time status response.
- Added regression coverage proving status no longer calls the nested second-snapshot method and that an unprotected legacy holding reports `current_open_stop_risk: null` / `within_budget: false`, never zero-risk.
- Implementation: [9c7221a](https://github.com/unknown-100105/FinAI/commit/9c7221aabb870e83988eb780904ca984d7944f62); tests: [72ca517](https://github.com/unknown-100105/FinAI/commit/72ca5179de9f8ce86813f91c0ff36335609d8ba8).
- Status at commit: code and regression committed; exact-head CI pending. No local test execution or Windows runtime verification is claimed.
- Boundary: this improves consistency of the paper-ledger status read. It does not add live broker execution, authenticated marks, gap risk, short-position stop models or exchange contract validation.

## Dec 12 — exposure-group regression syntax repair

- Parent code/test head `1e4c11b755c9a530685dfbbfcbf373e55ef3c773` corrected the Decimal-string assertion, but its Full Python Regression failed during collection because the same edit left an unmatched terminal `}` in `tests/test_risk_budget_new_exposure_group_api.py` (pytest SyntaxError at line 76). This was a test-file syntax issue; no production allocator logic failed in that run.
- Removed the stray brace in `91454a0a3698311c9260d922ca26305aaa481519`.
- Exact-head push/PR workflow lookups immediately after the fix returned no runs and no combined status. **Committed; exact-head CI pending.** Do not infer a pass from the parent Core/Knowledge successes or earlier commits.
- Scope remains limited to asserting the API's fixed-point Decimal serialization numerically. No production behavior was changed by this repair.


## Dec 12 — exposure-group regression syntax repair exact-head CI

- Code/test repair: `91454a0a3698311c9260d922ca26305aaa481519` removed the unmatched terminal brace from `tests/test_risk_budget_new_exposure_group_api.py`. No production allocator behavior changed.
- Documentation evidence head before this entry: `c529ffe56ff4453a42fc43196b139f99c1dba561`.
- Exact-head push workflows all completed successfully:
  - Core Validation #2337: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003673196)
  - Full Python Regression #2174: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003673241)
  - Knowledge Substrate #2007: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003673215)
- Exact-head pull_request workflows all completed successfully:
  - Core Validation #2338: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680149)
  - Full Python Regression #2175: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680134)
  - Knowledge Substrate #2008: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680162)
  - Research Schema #1265: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680538)
  - Concept Bottleneck #956: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680163)
  - Agent Skills Validation #102: [success](https://github.com/unknown-100105/FinAI/actions/runs/49003680164)
- This verifies the syntax repair and the exact tree at `c529ffe`; it does not validate unrelated later changes, run tests locally, or verify Windows interactive runtime. No production allocator behavior changed in the repair.


## Dec 13 — latest risk-budget CI evidence reconciliation

- Latest confirmed code/test repair in this sequence: `91454a0a3698311c9260d922ca26305aaa481519` (removes the unmatched brace in the new exposure-group API regression; production allocator logic unchanged).
- Exact push workflows on that SHA: Core Validation #2335 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003657630), Full Python Regression #2172 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003661263), Knowledge Substrate #2005 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003657607).
- Exact pull_request workflows on that SHA: Core Validation #2336 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662720), Full Python Regression #2173 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662681), Knowledge Substrate #2006 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662724), Research Schema #1264 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662711), Concept Bottleneck #955 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662693), Agent Skills #101 [success](https://github.com/unknown-100105/FinAI/actions/runs/49003662722).
- This confirms the exact code/test SHA only. The subsequent evidence-only matrix commit `fd2c047d7bf47897b973e2ccc329a16d7f6a39ec` has not been separately verified by exact-head CI in this check. No local execution or Windows interactive runtime is claimed.
- Next engineering priority remains closing the gap between the standalone allocator and a single atomic paper-order transaction that consumes trusted, ledger-derived risk/exposure inputs. Existing candidate group labels and market-data timestamps remain caller-supplied and unauthenticated; they must not be described as verified issuer/sector/feed provenance. No live brokerage orders, provider secrets, paid infrastructure or billing.



## Dec 13 — seeded multi-candidate risk-budget invariant stress test

- Added a deterministic 12-seed, nine-candidate-per-seed regression to `tests/test_trading_risk_budget.py`.
- Each generated batch exercises the allocator with simultaneous stop-risk, per-position, aggregate new-notional, total gross-exposure, caller-defined group-exposure, margin and required timestamp constraints.
- Assertions independently sum accepted allocations and verify that no shared risk, notional, gross exposure, group exposure or margin ceiling is exceeded; zero-sized abstentions remain non-negative and decisions remain in the documented paper-only set.
- Test commit: `885ba5af64452df5f9ae9c949444e3c7a8493f35`. GitHub Actions exact-head CI is pending; this test is committed, not yet CI-verified, and no local test execution is claimed.
- This is deterministic invariant stress coverage of caller-provided group buckets. It does not validate the truth of sector/issuer/correlation labels, calculate a covariance matrix, authenticate timestamps, or create an atomic broker-order control. The allocator remains paper-sizing only.



## Dec 13 — exposure-group canonicalization in portfolio risk allocator

- Canonicalized exposure-group labels by collapsing repeated/leading/trailing whitespace and applying Unicode-aware case folding before uppercasing. Both existing exposure-map keys and candidate labels now use the same canonical form.
- This closes a consistency gap with the paper ledger's classification normalization: labels such as `"Technology Services"` and `" technology   services "` can no longer create separate buckets or evade a configured group cap.
- Added regressions for canonical matching and duplicate-key collisions after normalization.
- Code commit: `945f00e0f4967a459cb842853964d032935d886d`; test commit: `bf4110ddae8e42287620d2410168266bdcc816ee`.
- Exact-head CI lookup at commit time returned no push workflow runs. The change is committed; **do not mark it CI-verified until GitHub Actions reports successful runs for the exact head**. No local test execution or Windows runtime verification is claimed.
- This is label normalization only. It does not authenticate sector/issuer classifications, prove correlation, validate exchange taxonomies, or couple this allocator atomically to paper-order placement.


## Dec 13 — allocator quantity-step serialization guard

- The allocator rounds returned units to eight decimal places. It previously accepted a caller-supplied lot step finer than that, which could produce an internally on-grid quantity that becomes off-grid after response rounding.
- The deterministic allocator now rejects quantity steps with more than eight decimal places before sizing; this is a fail-closed compatibility bound, not a claim that caller-supplied lot metadata is authoritative.
- Regression coverage accepts an eight-decimal step and rejects a nine-decimal step.
- Commits: implementation `685188ac584c9104c3007911a40d77a3071d3571`; test `035b80de8867ba63e4f46c26765800fca1958fcf`.
- Exact-head CI for the current branch head must be checked before marking this change verified. No local test run or Windows runtime verification is claimed.
- Boundary: exchange lot/tick metadata remains caller supplied; the allocator still does not resolve instrument specifications or authorize broker orders.

## Dec 13 — funding-arbitrage carry evidence (implementation head 886c014)

`funding_arbitrage` no longer treats synchronized cross-venue prices alone as sufficient evidence of funding carry. It now requires two fresh funding observations matched to the exact quote venue and contract, comparable interval lengths, synchronized observation times, and an explicit integer funding horizon.

Under the documented convention that positive funding is paid by longs to shorts, route-specific carry is calculated with the correct sign and added to quote-derived edge before costs. The response reports the funding component separately.

Missing, stale, mismatched or incomparable funding records abstain with `NO_TRADE`; generic caller edge is not a fallback.

Regression coverage: missing funding evidence, positive signed carry, stale/mismatched evidence and unequal intervals in `tests/test_strategy_suitability.py`. The file is included in Core Validation and the full Python regression.

Commits: implementation `e06209c87d4a2b417df7d3b84aa727427ef1182b`; tests `27800cfe03ea0db1323b19e136b2771d0dde32a1`; documentation `886c0143ed67e8404c55438c8358736091c03377`.

Exact head: `886c0143ed67e8404c55438c8358736091c03377`. Push Core Validation #49051177184 is queued; Full Python Regression #49051177179 is in progress; Knowledge Substrate #49051177458 is queued. Pull-request event checks are being checked separately. **Implemented and regression-covered; exact-head CI is pending, not yet verified.**

Limitation: funding rates, contract IDs, timestamps and venue data remain caller-supplied and unauthenticated. The calculation does not model exchange-specific funding caps, settlement timestamps, mark/index rules, changing rates, borrow, collateral, liquidation, transfer, latency or actual fills. This remains research screening only; no live orders.

### Dec 13 — arbitrage leg-identity validation ordering correction

- Exact-head Core Validation exposed one regression: when a funding-arbitrage pair used the same venue for both legs, the newly introduced missing-funding gate returned first and masked the more fundamental `CROSS_VENUE_QUOTES_REQUIRE_DISTINCT_VENUES` diagnostic.
- Moved underlying, venue and contract identity checks immediately after quote timestamp/synchronization validation and before funding-specific evidence checks. No acceptance gate was weakened; this restores deterministic primary-reason reporting.
- Fix commit: `60f93e3a0be973f52e58811d454ebeba91b5afdf`.
- The failing parent Core run had 1,034 passed / 1 failed; full Python Regression was still running at last poll. New exact-head push and PR runs have started (Core, Full Python Regression, Knowledge Substrate; plus PR Research Schema, Concept Bottleneck and Agent Skills). Results are pending; do not treat the parent failure as resolved until the fix head is green.

### Dec 13 — follow-up correction to arbitrage identity ordering

- A second exact-head CI run showed the first ordering patch had added the explanatory comment but omitted the three identity-return checks. The same regression therefore remained.
- Added the actual underlying, distinct-venue and distinct-contract returns before funding evidence evaluation in `0103cca145985b52e326aaa30470e6ad230d3447`. This is the corrective implementation head; the earlier `60f93e3` commit alone must not be treated as a fix.
- Exact-head push/PR Actions had not yet appeared at documentation time. Verification remains pending until the new SHA's Core and Full Python Regression workflows pass.


## Dec 13 — funding-arbitrage identity-ordering fix: exact-head CI verified

- The implementation correction at `0103cca145985b52e326aaa30470e6ad230d3447` places same-underlying, distinct-venue and distinct-contract checks before funding-specific evidence evaluation. The earlier `60f93e3` patch alone was incomplete; do not use it as evidence of the fix.
- Current PR branch head after the evidence reconciliation is `3a44a89c6bff1aa96512e1693e780a96bd8a0cb7`; the draft PR remains open/unmerged and targets `main`.
- Exact-head pull_request workflows all completed successfully: Core Validation #2388, Full Python Regression #2225, Knowledge Substrate #2058, Research Schema #1289, Concept Bottleneck #980, and Agent Skills Validation #126. Each conclusion is `success` for this exact SHA.
- The funding-arbitrage implementation remains research screening, not execution authorization. Funding/quote evidence and timestamps are caller-supplied and unauthenticated; actual exchange funding schedules, caps, settlement, borrow, collateral, liquidation, latency, transfer and fills are not modeled. No live orders or provider integrations are enabled.
- No local test run or Windows interactive runtime verification is claimed. Exact-head GitHub Actions are green; this does not imply production readiness.


## Dec 13 — funding-arbitrage route-selection regression coverage

- Added tests that exercise signed carry selecting the reverse route when both multi-level depth routes are complete, plus invalid funding horizons (zero, negative, fractional, over-limit, boolean and non-finite).
- Test commit: `f00f23df359fd2c8fe0ec1036f4616074598960c`.
- Current implementation branch head at the time of this note: `f00f23df359fd2c8fe0ec1036f4616074598960c`; this is test-only relative to the previously CI-verified arbitrage implementation.
- Exact-head push and pull_request workflow lookups currently return no runs and combined status is empty. **Committed, CI pending; not locally executed.** The earlier green `3a44a89` head does not verify this newer test commit.
- Research-only boundary unchanged: caller-provided quotes/funding data are not authenticated; no actual exchange schedule, settlement, fills, collateral, borrow, liquidation or live orders are modeled.


## Dec 13 — cost-aware two-venue depth abstention

- Extended the reusable order-book depth evaluator with explicit caller-supplied buy fee, sell fee, round-trip slippage and minimum net-edge inputs (basis points).
- When both legs fully walk, the result now reports gross edge, estimated costs and net edge separately. It returns `NO_TRADE / NET_EDGE_BELOW_MINIMUM` unless net edge is strictly above the configured floor. Incomplete depth continues to abstain without calculating edge.
- Added regressions for costs erasing the spread, a configured edge floor, invalid/non-finite/boolean cost assumptions, and preserved zero-cost backward compatibility.
- Exact code commits: `abd5c308a6a00012155eb06bc8d9516de39bc9eb`; tests: `188260c6e57b0531edea5409c738a2bc6bcc1180`.
- **Verification:** exact-head GitHub Actions must complete before this tranche is marked CI-verified. No local test run is claimed.
- **Boundary:** cost values are estimates supplied by the caller, not authenticated venue schedules or observed fills. The helper still does not model fee tiers, taxes, funding, borrow, latency, queue priority, settlement, or hedge failure; it does not submit orders and is not a live arbitrage signal.


## Dec 13 — arbitrage leg-specific fee accounting

- Corrected `trading_intelligence.order_book.evaluate_two_venue_depth`: buy fees now increase buy-leg acquisition outlay and sell fees reduce sell-leg proceeds, each on its own VWAP notional. Round-trip slippage is then subtracted once. Previously, both fee rates were approximated against the buy notional, which could misstate net edge when leg prices differ.
- Added a regression with asymmetric buy/sell fee rates and updated the existing cost-erased-edge assertion. Documented the exact cash-flow formula in `docs/ARBITRAGE_ORDER_BOOK_DEPTH_WALK.md`.
- Commits: implementation `acb487f87ac90edc9fe3d8f179ce116ba50caf28`; tests `fbcad74b91e918e0c233a911683684064141bc65`; guide `7cffe1eb0b029abaab0498e7bd77fd23fca5d386`.
- **Verification:** this is committed code and regression coverage; exact-head Actions for the final documentation head must complete before marking verified. No local test execution is claimed in this run.
- **Boundary:** inputs remain caller-supplied and unauthenticated; fees/slippage are estimates. Taxes, borrow, funding, venue latency, queue priority, market impact, settlement and hedge-failure risk remain outside this primitive. No orders are created; live brokerage remains disabled.


## Dec 13 — optional fail-closed arbitrage quote freshness

- Added an opt-in freshness gate to the two-venue depth evaluator: require both timezone-aware quote timestamps, enforce maximum age per leg and maximum cross-leg timestamp skew, and reject materially future-dated observations.
- Added deterministic replay support through an explicit now argument and machine-readable freshness diagnostics. Existing fixture callers retain compatibility unless the policy is enabled or timestamp evidence is supplied.
- Added regression coverage for missing, stale, skewed, future, naive/malformed and synchronized observations, plus strict boolean policy validation.
- Commits: implementation 4139fbdf4fd36fd091ec08094849563b402ebcf0; tests 2a5816df83cb0b1a2347682658a7ba3b0c43e052.
- Status: implemented and regression tests committed; exact-head CI and local execution have not yet been verified in this run.
- Boundary: timestamps remain caller supplied and unauthenticated. This is not exchange-feed authentication, atomic multi-venue snapshotting, executable arbitrage or a fill guarantee. No live orders.


## Dec 13 — arbitrage quote-freshness regression expansion

- Added a focused test module for the order-book quote freshness gate. It exercises synchronized fresh quotes, missing evidence, stale legs, cross-leg skew, materially future timestamps, naive/malformed timestamps, boolean/non-finite policy limits, and compatibility when freshness is not required.
- Test commit: `e589a9a4fe139060b36358efe425245aee2144d0`.
- This is test-only relative to the existing quote-freshness implementation. The assertions deliberately distinguish a positive gross spread from a permitted decision: invalid timing must still produce `NO_TRADE`.
- Verification: exact-head GitHub Actions and local execution are not yet confirmed. Do not infer a pass from the earlier documentation head or other workflows.
- Boundary: caller timestamps remain unauthenticated; no feed identity, sequence continuity, synchronized atomic snapshots, venue fees/taxes/funding, latency, queue priority, transfer, settlement or executable fill is established. No live order path is introduced.


## Dec 13 — strict arbitrage future-timestamp rejection

- Tightened `trading_intelligence/order_book.py`: any quote timestamp later than the evaluation clock now fails closed as `QUOTE_TIMESTAMP_IN_FUTURE`; removed the prior 30-second future tolerance.
- Expanded regression tests for a one-microsecond future observation, negative age/skew limits, partial timestamp evidence, and exact zero-age/zero-skew boundaries.
- Commits: implementation `2fed82c5c451858c44cb67effcc85c614b5de886`; regression tests `23b8b8dd3c9822577ad7f40ea668bac3f3b88390`; policy documentation `8218c892ba48b3744043f3a0c6d34eee8b500fd3`.
- Status: implementation and regression cases committed. Exact-head Actions and local execution are pending; do not mark this tranche verified until they complete.
- Limitation: both the quote timestamps and evaluation clock are still caller-supplied by this research primitive. This is not trusted feed provenance, authenticated venue time, an atomic cross-venue snapshot, or executable arbitrage. No live order path is enabled.


## Dec 13 — two-venue depth research API integration

- Added POST /api/v1/trading-intelligence/arbitrage/two-venue-depth, wiring the existing deterministic order-book depth walker into the application API.
- Both timezone-aware venue observation timestamps are mandatory at the API boundary. Evaluation time is generated server-side; the client cannot backdate a quote by supplying a historical now value. Quote age, cross-venue skew, bounded depth, fees, slippage and minimum net-edge inputs are validated.
- The response explicitly marks RESEARCH_ONLY, CALLER_SUPPLIED_UNVERIFIED_ORDER_BOOK, live_market_data=false and broker_execution=false. This is not an authenticated feed adapter, atomic snapshot, live monitor or order path.
- Added API regression tests for valid depth, missing timestamps, future timestamps, stale timestamps, attempted client clock override, boolean numeric coercion and costs erasing edge.
- Commits: API 231ab0f7dd9cb73a18198f4b6e5f963580bc6f91; tests c45080e1e19f20cbd0b222549c69a0fce815283f; documentation ecd4ed33873bde3a8013549786ce209d3be9d7aa.
- Exact-head CI on documentation head ecd4ed3: push Full Python Regression and Knowledge Substrate are queued at the last lookup; no PR-event runs were returned. This integration is committed but not yet CI-verified. Do not infer success from the earlier 1de5379 head.
- Remaining: authenticated venue adapters, provider sequence/signature validation, clock synchronization, atomic cross-venue snapshots, latency/queue/market-impact modeling, taxes/funding/borrow and execution remain outstanding. No live orders or paid services.


### Dec 13 CI triage — arbitrage API cost test fixture

The first exact-head Core Validation run found one failing assertion in the new API test: the fixture used a 100 bps gross spread but only 60.1 bps of combined modeled costs, so the API correctly returned DEPTH_COMPLETE. This was a test-fixture error, not a calculation failure. Increased each fee/slippage assumption so modeled costs exceed the gross spread. The run reported 1 failed and 1,068 passed in the backend-keyless suite; frontend build, Windows launcher parse, RAG/keyless and research workflows passed. Corrected test commit follows; rerun exact-head CI before marking the API tranche verified.


### Dec 13 follow-up — venue identity and CI fixture correction

- The first backend-keyless run exposed an incorrect cost-erasure test fixture: a 100 bps gross spread exceeded the 60.1 bps modeled costs. Increased the test fees/slippage above gross edge; no production formula was changed.
- Extended the API request/result with explicit instrument, buy venue and sell venue identifiers; case-insensitive same-venue pairs are rejected. These identifiers remain caller assertions, not authenticated venue identity.
- Commits: API `6ce3ae6ae5c4111f0de16d28090f2fd09e90e547`; tests `eb8721b78ffb3d34a5e0ef9a1d6823e07e199a1a`.
- Exact test-head Core Validation and Full Python Regression have been queued. The earlier Core Validation failed only the erroneous cost-erasure assertion (1 failed, 1,068 passed); the exact corrective head must pass before this tranche is marked verified.


## Dec 13 — two-venue arbitrage quote-currency P&L

- **Implemented:** depth-complete two-venue evaluation now reports buy/sell notionals, gross quote-currency P&L, fee estimates charged on each leg's own notional, slippage estimate, and net quote-currency P&L.
- **Tested (CI pending at handoff):** regression cases cover asymmetric buy/sell fee rates and assert that incomplete depth yields `NO_TRADE` with all P&L fields null. Code/test commits: `322d37f7d6e8ab973741b1920dcb24544ff16955` and `a103ec356060c020e10da606a29fba7d2adc61b0`.
- **Documented:** assumptions and limitations in `docs/ARBITRAGE_ORDER_BOOK_DEPTH_WALK.md`; quote denomination intentionally remains unspecified because exchange contract metadata is not integrated.
- **CI evidence:** for the exact test commit, push and PR Research Schema, Knowledge Substrate, Concept Bottleneck and Agent Skills checks passed where applicable; Core Validation and Full Python Regression were still in progress at the last check. The latest docs-only commit has no separate workflow run. Do not mark this tranche CI-verified until both core and full regression complete successfully on the test commit.
- **Not integrated/verified:** authenticated feeds, exchange symbol/contract metadata, FX conversion, funding/borrow/tax/settlement, venue latency/queue priority, synchronized snapshots, atomic hedged execution, and live broker path. Research-only caller supplied inputs; no live execution.


## Dec 13 — arbitrage P&L abstention on invalid quote timing

- **Implemented:** quote-currency notional, fee and P&L fields are emitted only when both depth legs complete and any supplied quote timestamps pass freshness and synchronization checks. A stale, future-dated, partial or skewed timestamp pair suppresses all monetary fields while preserving depth/edge diagnostics and NO_TRADE.
- **Regression tests added:** complete-depth cases with future, stale and skewed observations assert that all seven monetary fields remain null.
- **Documented:** `docs/ARBITRAGE_ORDER_BOOK_DEPTH_WALK.md` distinguishes unauthenticated offline fixtures from timestamp-gated evidence.
- **CI:** pending for this new code/test head; prior green runs do not verify this tranche.
- **Limitations:** caller-supplied books and timestamps remain unauthenticated; valid timestamps do not establish venue sequence, atomic snapshots, actual fills, FX denomination, funding, borrow, taxes or settlement. Live execution remains disabled.


## Dec 13 — arbitrage future-timestamp gate consistency

- Removed the 30-second future-time grace from strategy suitability quote evidence. Any future-dated leg now returns `NO_TRADE / ARBITRAGE_QUOTE_FUTURE_TIMESTAMP`, consistent with the two-venue depth freshness policy.
- Added a regression using a quote one second ahead of evaluation time.
- Commits: implementation `9705a8b8a4b36aac07b3244dbc3634ee047235e9`; test `655ce1a3fe407bcbca56048886007bfbff454c7f`.
- Exact latest head after this matrix update must be checked in GitHub Actions; no CI pass is claimed until exact-head runs complete.
- Timestamp checks still rely on caller-supplied observations and the server process clock; authenticated feed receipt/sequence provenance remains outstanding. No order path was enabled.


## Dec 13 — two-venue identifier validation follow-up

- Implementation: `945348370fb0039d032879dfe580b5e840748a6b` — the research-only depth API trims `instrument`, `buy_venue` and `sell_venue` identifiers and rejects blank/control-character values. Distinct-venue validation therefore runs on normalized identifiers.
- Regression tests: `1b2d600bafef6fc54b7983f989b59cfdaa01e278` — API coverage for canonical response values, whitespace-only/control-character rejection and venue equality after case/whitespace normalization.
- Documentation: `5d5ef505849667a07cd7dc4354d811f1c85b3329`.
- CI: push Knowledge Substrate on the documentation head is running; Core Validation and Full Python Regression are queued at last lookup. The code/test commits have push Core and Full Regression running; PR Core/Full Regression plus Research Schema/Concept Bottleneck were also running, while PR Knowledge and Agent Skills had passed. **This tranche is not yet marked CI-verified.** See exact-head Actions before changing status.
- Boundary: normalized identifiers are not venue authentication, contract identity proof, atomic book snapshots or live execution permission. All market books remain caller-supplied and unverified.


## Dec 13 — exact-head CI regression correction

- The first exact-head CI run for identifier validation found two failures in the new tests: the fixture supplied the literal two-character sequences `\\t` and `\\n`, not actual tab/newline control characters. The production validator was not the failing component; the test did not exercise its intended input.
- Corrected the test values to actual tab and newline characters in commit `91cbaa901fceebc8b87fe519d4771560292fab7a`.
- Exact-head Core Validation and Full Python Regression have been triggered by this test-only correction. Do not mark verified until the new SHA's runs complete. The previous head's failure was 2 invalid test fixtures; remaining tests passed (Core: 1,076 passed; Full suite: 1,472 passed).
- Scope remains research-only: identifiers are normalized but not authenticated; no atomic venue snapshots, verified exchange contract identity, or live execution is implied.


## Dec 13 — Unicode market-identifier hardening

- Implemented: the two-venue research API now rejects Unicode control (Cc), format/bidi (Cf), surrogate (Cs) and line-separator (Zl/Zp) characters after trimming. Ordinary Unicode letters remain permitted. This closes log/audit ambiguity that ASCII-only control checks missed.
- Regression coverage: added C1 next-line, bidi override and Unicode line-separator cases alongside existing ASCII tab/newline cases in tests/test_trading_intelligence.py.
- Safety boundary: normalized printable identifiers are still caller labels, not authenticated venue or instrument identity. Feed provenance, exchange contract-master validation and live execution remain external/unimplemented.
- Verification: code and tests are committed; exact-head Core Validation and Full Python Regression must pass before this tranche is marked verified. No local test execution is claimed.


## Dec 13 — canonical Unicode normalization for arbitrage identifiers

- **Implemented:** the two-venue depth API now trims and NFC-normalizes instrument, buy_venue, and sell_venue before validation, equality checks, and audit response serialization. NFC is chosen over NFKC so canonically equivalent Unicode encodings compare consistently without compatibility-folding potentially meaningful identifier characters.
- **Regression coverage:** composed/decomposed accent forms are tested both for canonical response output and same-venue rejection after Unicode normalization.
- **Verification:** implementation, tests and this matrix entry are committed. Exact-head Core Validation and Full Python Regression must complete successfully before this tranche is marked CI-verified; no local execution or Windows runtime test is claimed.
- **Boundary:** Unicode normalization is not venue authentication, exchange instrument-master validation, contract identity, feed provenance, or permission to execute. Caller-supplied books remain research-only and live brokerage remains disabled.

## Dec 14 — concurrent paper per-symbol notional reservation regression

- Added a two-connection SQLite race regression for the per-symbol paper position-notional ceiling.
- Two simultaneous BUYs each request INR 300 against a INR 500 per-symbol cap. Exactly one may commit; the second must observe the committed position under the serialized transaction and reject the projected INR 600 exposure.
- Test: `tests/test_paper_concurrent_orders.py::test_concurrent_buys_cannot_both_cross_same_symbol_position_cap`.
- Commit: `0e178e61ed2d5976129d7c0a14dd644182f299cc`.
- Exact-head pull_request workflows were observed in progress at the time of this note (Core Validation, Full Python Regression, Knowledge Substrate, Research Schema, Concept Bottleneck, Agent Skills). This tranche is **committed; exact-head CI pending**. No local test execution or Windows runtime verification is claimed.
- Scope: paper simulator only; this regression demonstrates serialization for the existing per-symbol cap, not broker concurrency safety or exchange-side controls.


## Dec 14 — order-book residual depth must not be rounded into a fill

- Removed the relative floating-point epsilon that previously changed any remaining quantity below a tolerance into zero. The depth walker now reports complete only when the requested quantity is actually consumed by the supplied levels.
- Added a regression using a level with a residual of approximately 5e-13 units; it must remain incomplete and return `ORDER_BOOK_DEPTH_INSUFFICIENT`.
- Code commit: `8c0a5061ebc1425a6e89fc857312ed0ac342a9da`.
- Regression commit: `5174f3cd4b78cf85a58de653a0d630316026e4b6`.
- Exact-head CI for `5174f3c` is pending at this checkpoint; do not mark this change verified until the push and PR workflow families complete successfully. No local test execution is claimed.
- This is a conservative simulator/research depth classification fix. It does not model exchange lot-size rounding, queue priority, partial-fill cancellation, atomic venue snapshots, latency or actual fillability. No orders are sent.


## Dec 14 — paper concentration-key Unicode hardening

- Sector and issuer grouping labels are now NFC-normalized before whitespace/case canonicalization. Canonically equivalent Unicode spellings therefore map to one concentration bucket.
- Reject Unicode control, bidi/format, surrogate and line-separator characters before whitespace normalization. This prevents invisible formatting characters from being silently removed or used to disguise distinct grouping keys.
- Regression coverage includes composed/decomposed accents, tab/newline, C1 next-line, bidi override and Unicode line separator.
- **Boundary:** labels remain user-supplied classifications, not authoritative exchange/issuer master data. NFC/casefold prevents some representation-based bucket splitting; it does not solve visual confusables or verify sector/issuer identity. Concentration enforcement remains paper-ledger-only.
- Exact-head CI must pass before this change is marked verified; no local execution or Windows runtime test is claimed.


## Dec 14 — Unicode-safe exposure grouping keys

- Hardened `trading_intelligence.risk_budget.normalize_exposure_group`: identifiers are type-checked, NFC-normalized, whitespace-canonicalized and case-folded; C0/C1 controls, Unicode format controls (including bidi and zero-width formatting), surrogates and line/paragraph separators are rejected rather than stripped.
- Added standalone regression coverage in `tests/test_risk_budget_unicode.py` for canonical equivalence, case/whitespace normalization, unsafe controls, bidi/zero-width characters, non-text inputs and length bounds.
- Commits: implementation `4fbf82bd37162ca78ef66a7fb9c5e0acc527f02f`; tests `131d3b75c69fbe0f30b6950208ef60eda704cf9c`.
- **Verification:** committed; exact-head CI has not yet been observed. No local execution is claimed. This protects grouping-key parsing only; it does not authenticate sector/issuer classification or prove that caller-supplied group labels are truthful.


## Dec 14 — two-venue arbitrage accounting invariants

- Added `tests/test_order_book_accounting_invariants.py` with regression coverage for asymmetric buy/sell fee bases, reconciliation between quote-currency net P&L and reported net edge, incomplete depth abstention, and stale-quote P&L suppression.
- The tests exercise the pure order-book evaluator without external feeds or credentials. They do not authenticate venue identity, prove fillability, or validate live execution.
- Test commit: `485fdf00446254872308846257db676012e02016`.
- Exact-head push and PR workflows must complete before this tranche is marked CI-verified. No local execution or Windows runtime test is claimed.


## Dec 14 — bounded order-book depth inputs

- **Implemented:** `trading_intelligence/order_book.py` now rejects more than 5,000 levels per side before parsing entries. This bounds CPU/memory work on untrusted caller-supplied research payloads.
- **Regression coverage:** `tests/test_order_book_accounting_invariants.py` asserts 5,001 levels are rejected and the 5,000-level boundary remains accepted.
- **Commits:** implementation `aca191b97b040a2beb4a2de30eb79fbb318988b2`; tests `1eef40a933f8c3ec46a07171401dbbfdc8360ad7`; depth contract docs `432f47ae0c8f4014f2d485bae6282a31b8dd4edc`.
- **Verification:** the preceding test-correction head `a8c8731433782519e9e6a4c5fea5e44d62a0b9c6` passed push Core Validation, Full Python Regression and Knowledge Substrate, and PR Core Validation, Full Python Regression, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills Validation. The new bounded-input commits have no returned exact-head Actions runs yet; they are committed, not CI-verified. No local execution or Windows runtime check is claimed.
- **Boundary:** the cap is a defensive parser bound, not exchange metadata, authenticated feed provenance, queue/fillability evidence or a live execution control. No orders are sent.


## Dec 14 — order-book floating-point overflow rejection

- Hardened `trading_intelligence/order_book.py`: after each price × filled-size multiplication and cumulative notional addition, reject non-finite results. Finite inputs alone do not guarantee finite arithmetic.
- Added regression cases for single-level multiplication overflow and multi-level accumulation overflow; the accumulation fixture is sorted by best ask first.
- Commits: implementation `fe525d7b72d02eb1c4d314295d9825ac7ba356f6`; tests/fix `20a08e1aaa53d7c6ee998b3839d8f971e9523ff5`, `3570ce732f2dcf21bb3f2b2075e588c92cf3f44d`; documentation `2a6152c0cc1fc48c7d7e959a13fd4e5804a60c9f`.
- **Verification:** awaiting exact-head CI. The connector does not run repository tests locally; no local test or Windows runtime result is claimed. This numeric guard does not authenticate book data or model executable fills.


## Dec 14 — malformed order-book side input hardening

- walk_book now type-checks side before set membership. Previously an unhashable value (for example a list or dict) raised an incidental TypeError; it now consistently fails closed with the documented ValueError contract.
- Added parameterized regression cases for list, dict, None, and integer side values.
- Commits: implementation f56f79938f33d4f8135df9ed22def8e37bffc4f8; tests 934f54b268140e6366fa5e6b3470ba6f26e22bad.
- Exact latest commit workflow lookup returned no push or pull-request runs. This tranche is committed, not CI-verified; no local test execution is claimed.
- Boundary: this validates input handling only. It does not authenticate venue books, model execution latency or guarantee fills.


## Dec 14 — arbitrage numeric overflow abstention

- Hardened `evaluate_two_venue_depth` against finite inputs whose derived edge, cost-adjusted edge or quote-currency P&L overflows IEEE-754 finite range. The evaluator now raises a validation `ValueError` rather than returning an infinite/NaN economic result.
- Added regression cases for extreme buy/sell price ratios and fee arithmetic overflow in `tests/test_order_book_accounting_invariants.py`.
- Commits: implementation `658c90cab3c6c4b7c33b544ab13e73cd3871a329`; tests `c6367b15794f74149a78d9ca5309bb4f872682ef`.
- Exact test-head CI is pending: push Core Validation and Knowledge Substrate are running; push Full Python Regression is queued; PR Full Python Regression and Research Schema are running; Agent Skills and PR Knowledge Substrate are queued. No test pass is claimed until the exact head completes.
- This is numeric-domain hardening only. It does not authenticate books, guarantee fillability, model queue/latency, funding, borrow, taxes or settlement, or enable brokerage execution.

## Dec 14 — explicit long/short strangle strategy coverage

- Added separate `long_strangle` and `short_strangle` entries to the market strategy catalog rather than treating the two positions as one interchangeable strategy.
- Both entries are labelled `implemented_limited` because the existing generic European multi-leg payoff engine can inspect their leg payoffs; this does not imply a probability-of-profit model, volatility-surface model, broker margin calculation or exchange contract validation.
- The short-strangle disclosure explicitly calls out very large two-sided tail loss and theoretically unlimited call-side loss; prerequisites require same-underlying/same-expiry legs and verified contract multipliers plus independent margin/assignment checks.
- Added catalogue regression coverage for both distinct IDs, status, asset class, prerequisites and risk disclosures.
- Commits: catalog `520288562bc1b15c49c73f0aad311c3302cbaf75`; tests `408d2e5fef994e21bc056e17d428b0c99e10203d`.
- Exact-head CI has been triggered by the branch updates; no test pass is claimed until Core Validation and Full Python Regression complete on the final head. No local test run or Windows runtime test is claimed.
- Boundary: strategy catalogue coverage is not a recommendation or a live options chain. American exercise, early assignment, exchange margin, lot/tick metadata, taxes and settlement remain external/unverified. Live brokerage stays disabled.


## Dec 14 — sub-picounit order-book precision regression

- Exact prior head `3cc58b72a5453ccaf97249eafccf8649385e9357` ran Full Python Regression #2410 and failed one case: `1,552 passed, 1 failed`. The tiny-price case exposed an additional defect: `walk_book` rounded a valid average price/notional (for example `1e-308`) to 12 decimal places, turning it into zero before the ratio check and causing `ZeroDivisionError`.
- Fixed `trading_intelligence/order_book.py` to preserve the raw finite float precision in returned average price and notional. The two extreme-ratio cases now reach the finite/positive ratio guard and fail closed with `ValueError`, rather than leaking division errors. Added a regression proving a valid sub-picounit price and notional remain non-zero.
- Commits: implementation `db7760baaab2654dfeb10736b88cec9ae84793d8`; regression `5d69a71a1207f6f51098ae3c5e4e90fb1f1747fa`.
- Exact-head CI for the new test head has not yet been observed. This is committed, **not yet CI-verified**; no local test run is claimed.
- Existing boundary remains: caller-supplied order books and cost assumptions are research inputs, not authenticated feeds or executable fills.


## Dec 14 — suitability gate strict input validation

- Hardened `evaluate_suitability` to validate the evaluation timestamp independently, reject boolean/non-numeric sizing and cost inputs, validate strategy IDs, metadata tuples and event-context flags, and reject naive or malformed datetime objects.
- This closes Python-specific type-coercion and malformed-caller gaps at the domain boundary; it does not integrate the gate into scanner selection or the atomic paper-order transaction.
- Implementation: `2bed27ce8643ec0b03db9eb817d5ca54bf9e8943`; regressions: `586b4fb65d778297e622614f9599d0b961444971`; documentation: `78509f679036a3d606c509dbedeaf19abc9a6a2e`.
- Status: committed; exact-head CI is required and pending at the time of this entry. No local test execution or Windows runtime check is claimed.
- Live brokerage remains disabled; no paid services, provider credentials or live market data used.


## Dec 14 — market-regime derived-metric overflow guard

- **Implemented:** `trading_intelligence/market_regime.py` computes log returns with log-price differences, avoiding raw-price ratio overflow/underflow. Non-finite derived trend/volatility now abstains as `NO_TRADE / NON_FINITE_DERIVED_METRIC` and omits the invalid metrics.
- **Regression added:** `tests/test_market_regime_diagnostics.py` covers an extreme but finite `1e-308` → `1e308` endpoint range.
- **Commits:** code `ee673f7a5115383b7eb0aac4116728ea63df3024`; test `41ea02ed49dbf51dd7c44a2b93a7e7242844a3bb`; documentation `ac3aea09b5f3d5d9f13cb92be6ca1510725bea51`.
- **Verification:** GitHub Actions lookup for the exact code/test head returned no push or pull_request runs at the time of recording. Committed; CI verification pending. No local execution or Windows runtime test is claimed.
- **Boundary:** numerical robustness only; regime thresholds remain heuristic and regime diagnostics are not calibrated alpha, trade signals or portfolio risk authorization.


## Dec 14 — suitability-gate validation assertion correction

- The exact-head Full Python Regression run for `f88bdda02e648fc985800f00bc55576304547f4d` failed 3 tests (1,566 passed): the implementation correctly emitted `finite non-negative number`, while three negative-input tests expected the different phrase `finite and non-negative`.
- Corrected only the three test regex expectations to match the existing explicit validation contract; production logic was not weakened or changed.
- Test commit: `5a6f76c58eb46aa172021703bddeed611e07aa9a`.
- Exact-head Actions lookup currently returns no push or PR workflow runs for this correction. **Committed, CI pending; not verified.** No local test execution is claimed.
- This correction does not close the separate integration gap: the suitability gate is not yet wired atomically into scanner ranking and paper order placement. Market-regime diagnostics remain screen-only. Live execution remains disabled.


## Dec 14 — suitability gate exposed as an API

- Added `POST /api/v1/trading-intelligence/suitability/evaluate`, using server UTC evaluation time and the shared deterministic `evaluate_suitability` domain gate.
- The strict request schema rejects unknown fields, bounds costs/risk/age/metadata, normalizes strategy IDs and metadata labels, and requires timestamps to be timezone-aware when supplied.
- Response includes stable abstention reasons, net edge after caller-declared fees/slippage/other costs, and explicit `RESEARCH_ONLY`, `live_market_data=false`, `broker_execution=false` metadata. `TRADE_CANDIDATE` is not order authorization.
- Added API tests for pass, costs erasing edge, missing/stale timestamps, missing metadata, missing event context, risk breach and strict schema/timestamp validation; included the new tests in Core Validation.
- **Integration boundary:** edge, cost, risk, metadata and observation timestamp are still caller-supplied; the API does not authenticate data or infer expected returns. It is not yet atomically wired into scanner ranking or the paper-order transaction. Do not use it as live trade permission.
- Commits: API `6556d1f948ec103d7781c6fdebf5e4f585983973`; tests `49c9d607b48f6f3638cdfa60b7d1d1c59669a337`; Core workflow `d721e1e430b8e21994c54e85735241b3daafc651`.
- Exact-head CI is triggered by the workflow update; pending until the exact head's push and PR checks finish. No local execution or Windows runtime testing is claimed.


## Dec 14 — two-venue arbitrage ancillary cost reserve

- Extended the deterministic order-book evaluator and `POST /api/v1/trading-intelligence/arbitrage/two-venue-depth` with optional `other_cost_bps`, applied against buy-leg notional after per-leg fees and round-trip slippage.
- Response exposes the reserve in `cost_assumptions` and `estimated_other_cost_quote`; the amount is included in net edge and estimated net P&L. This lets callers conservatively include aggregate funding/borrow/tax/transfer estimates without pretending FinAI has those provider schedules.
- Added helper and API tests for cost accounting, cost-erased NO_TRADE and boolean rejection. Updated the arbitrage and trading-intelligence docs.
- Commits: engine `d6d1b5f`; API `90ae6d7`; helper tests `94d0c4f`; API tests `0c9a908`; docs `27a9b7f`, `81ee1ef`.
- **Status:** implemented and regression tests committed; exact-head CI has not yet been queried for the final head. Not verified until Core Validation and Full Python Regression pass on the exact final SHA.
- Boundary: `other_cost_bps` is an unauthenticated caller estimate on buy notional. It is not a funding, borrow, tax, transfer, settlement or venue-cost model; no live quotes or orders are involved.

## Dec 14 — ancillary arbitrage reserve accounting regressions

- Added a reconciliation test spanning all five ancillary reserve components (miscellaneous, funding, borrow, tax, transfer). It verifies component quote amounts sum to the combined buy-notional reserve and that fee/slippage/reserve-adjusted cash P&L reconciles to the reported net edge.
- Added strict boolean rejection for each individual component and an aggregate 10,000-bps ceiling test where every component is individually within its own bound.
- Test commit: `1dd349c6f8e4c0acf3dfe5dd97aeb5db5d186312`.
- Status: test code committed; exact-head CI pending. No local execution is claimed.
- The reserves remain caller-supplied assumptions. No real funding, borrow, tax, transfer, latency, venue depth authentication or executable arbitrage is established.


## Dec 15 — arbitrage quote-currency precision

- Fixed a precision-loss defect in two-venue depth accounting: fixed 12-decimal rounding could serialize small but valid quote-currency notionals and P&L as zero while retaining a positive basis-point edge.
- The evaluator now returns the raw finite float values for notionals, leg fees, slippage, ancillary reserves and gross/net P&L. Currency-aware formatting belongs in the UI, not in the calculation boundary.
- Regression coverage uses a 1e-15 quote notional and 1e-17 positive P&L, then recomputes net edge from the returned values.
- Commits: code `613445a9123ee0838c8401fa463c2399ef4337b6`; test `8392d1edf65b9f78a4cf144c72e3c87364e208ef`; arbitrage documentation `efe3e133054dcf7adab18a6ca85a5433d0841ddc`.
- Status: implemented and regression test committed. Exact final-head CI is pending; do not mark verified until Core Validation and Full Python Regression (plus applicable PR workflows) pass on the resulting SHA. No local test execution is claimed.
- Boundary: preserves numeric precision only; books and fee/slippage/funding/borrow/tax/transfer assumptions remain caller-supplied and unauthenticated. No live feed, execution, funding model or broker capability is added.


## Dec 15 — risk allocator venue-grid and grouped-exposure regression

- Added focused regression coverage for venue tick-size alignment: off-grid entry and stop prices are rejected, while aligned prices remain eligible for paper sizing.
- Added a ranked-batch test proving the group exposure cap is shared across candidates after canonical group normalization; the first higher-net-edge candidate consumes the available group capacity and the next candidate returns NO_TRADE / GROUP_EXPOSURE_CAP_EXHAUSTED.
- Test commit: fafd2a7e62669648f74953eaf839223507d812aa.
- The implementation already enforced these rules; this tranche closes a regression-coverage gap and does not claim new market-data, exchange-specification or live-order integration.
- Exact-head CI must pass before this tranche is marked verified. No local execution or Windows runtime smoke test is claimed.


## Dec 15 — large-request partial-fill precision

- Fixed a floating-point reporting defect in `walk_book`: computing filled quantity as requested minus remaining could erase a small real partial fill when the requested quantity was very large (e.g. request `1e16`, one unit available).
- The walker now accumulates executed quantity directly from consumed levels, preserving partial fill quantity, VWAP and notional while still abstaining on incomplete depth.
- Regression: `tests/test_order_book_depth.py::test_partial_fill_quantity_is_not_lost_when_requested_size_is_huge`.
- Code commit: `5391a47fbc88ad4c470e0722eae8dfdd1940826b`; test commit: `2086aec0364a3c7f868a8b827020ddabda9d25e5`.
- Documentation is committed separately below. Exact-head CI must complete on the final resulting SHA; no local test run is claimed. No feed authentication, fill guarantee or live execution is added.


## Dec 15 — arbitrage edge precision consistency

- Code: `trading_intelligence/order_book.py` now returns unrounded finite `gross_edge_bps`, `estimated_cost_bps` and `net_edge_bps`. The decision already used raw values; this avoids a contradictory response where a positive edge passes the strict floor but is rounded to `0.0` in the API.
- Regression: `tests/test_order_book_accounting_invariants.py::test_reported_net_edge_preserves_precision_used_by_strict_decision_gate` covers a positive edge smaller than the former eight-decimal-bps rounding threshold.
- Documentation: `docs/ARBITRAGE_ORDER_BOOK_DEPTH_WALK.md` records that API consumers should format only at presentation time.
- Commits: code `eb674ac287bc734556eeb9ae63fc5af8061ce477`; test `5ba2738de511a6ae3019ff52bff1b1ff4ac69cd9`; docs `7d53ca27c0368390c5e1969245674f952f792ca9`.
- Verification: GitHub Actions push and pull_request lookups for the documentation head returned no runs. This tranche is committed but **not CI-verified**; no local test run is claimed. The immediately preceding head `6f5dfee05ef27ca5c599b523be3d9ec96aed5b0b` had the returned push and PR workflow families successful, but those checks do not verify this change.
- Boundary: this is numerical response consistency only. It does not validate quote authenticity, executable fills, fee schedules, funding, borrow, taxes, venue permissions or live arbitrage. No live order path was added.


## Dec 15 — exact-head CI repair

- CI for prior head `882d0985ce1ea39f9c34e763b846608b42f681f0` failed Core Validation and Full Python Regression on one brittle exact-float assertion in the zero-cost two-venue depth test. The implementation's raw gross/net edge calculations differed by approximately 9e-14 bps due to floating-point evaluation order; all other returned workflow families passed.
- Replaced the exact equality with `pytest.approx` in `tests/test_order_book_depth.py`; production logic and thresholds unchanged.
- Repair commit: `b6ce9630854998a2792ded9127c43b6e12a57e11`. Exact-head CI has not yet returned; this repair is committed, not yet CI-verified.


## Dec 15 — suitability API freshness fixture correction

- Exact-head Full Python Regression on `5a2fda6374ae8d1cd228f194913f4414328f815d` reported 1,633 passed / 1 failed: `tests/test_strategy_suitability_api.py::test_suitability_api_returns_research_candidate_not_order_authorization`.
- Root cause: the API test captured `NOW` once at module import and reused a timestamp 10 seconds old. Full-suite collection/execution can take longer than the 60-second freshness policy, so the supposedly fresh fixture legitimately became stale and the production gate correctly returned `NO_TRADE`.
- Changed only the valid-fixture timestamp to be computed at payload construction (`datetime.now(timezone.utc) - 10 seconds`). The explicit stale/future/missing timestamp cases remain unchanged. No production freshness gate was weakened.
- Test fix commit: `92368ae2ba3f726e1417a765ec946034107a0644`.
- Exact-head push/PR Actions were not yet returned at documentation time. Status: fixture correction committed; exact-head CI pending; no local test execution claimed.
- This is a deterministic test-fixture timing repair, not evidence that caller-supplied timestamps are authenticated. Live feeds and brokerage remain disabled.


## Dec 15 — risk allocator response precision

- **Implemented:** portfolio risk allocation responses now preserve raw finite units, quote notional, risk-per-unit, total stop risk, stop execution reserve and estimated initial margin. Currency/venue display formatting is left to clients.
- **Regression:** `tests/test_trading_risk_budget.py::test_allocation_response_preserves_sub_cent_notional_and_stop_risk_precision` verifies a positive 1e-15 notional and 5e-16 stop risk remain positive in the response instead of rounding to zero.
- **Commits:** allocator `5c8190a05db7aed55bba9c8673bb914d486f9c92`; regression `daf415f731c47e46d372c79af1cefc582043a38c`; documentation `9d3628afacb759b2ca20c02679205ecde3040ae2`.
- **Verification:** exact-head Core Validation, Full Python Regression and applicable PR workflows must complete before this change is marked verified. No local test execution or Windows runtime check is claimed.
- **Boundary:** numeric response precision only. This does not add authenticated instrument precision, exchange margin, live feeds or order execution. Consumers must format for display without feeding rounded values back into calculations.


## Dec 15 — risk allocator CI regression repair

- **Exact failing head:** `a2c82c03fe8d227f905c4c49e325d97068903a1b`.
- **Evidence:** push Core Validation #2724 and PR Core Validation #2725 failed in `backend-keyless`; push Full Python Regression #2561 and PR Full Python Regression #2562 failed. The exact pytest output showed two incorrect expectations in `tests/test_trading_risk_budget.py`: the sub-cent fixture allowed 20 units while asserting 1, and the tiny-stop case expected rejection although a finite notional ceiling safely dominated the overflowing intermediate risk quantity. Other listed jobs passed: frontend build, RAG keyless, Windows launcher parse, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills.
- **Correction:** test-only fixture corrections on the branch. The sub-cent case now sets a risk budget that sizes exactly one unit. The tiny-stop case now asserts the finite capped allocation. Production allocator behavior was not changed.
- **Commits:** test correction `5a0f11909930aa6b807f3ec85d71271b60609230`; explanatory docs `ac5916015629207fde96bd15d042d72395471f5e`.
- **Status:** corrective tests/docs committed; latest exact-head CI must complete before verified status. No local test execution or Windows runtime verification is claimed.
- **Safety:** paper sizing only; no live orders, paid services, or credentials. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 15 — exact-head CI repair: extreme tick test field name

- Exact failing head Actions runs: Core Validation [49563987625](https://github.com/unknown-100105/FinAI/actions/runs/49563987625) and Full Python Regression [49563987679](https://github.com/unknown-100105/FinAI/actions/runs/49563987679) each had one failure in the new extreme-scale tick regression; the remaining selected tests passed (1,189 and 1,642 respectively). Knowledge Substrate passed.
- Log inspection identified a test-only KeyError: the allocator response contract exposes `units`, while the new assertion incorrectly read `allocated_units`. Corrected the assertion to inspect `units == 0`; no production code or risk behavior changed.
- Test fix commit: `4e747c3dee76bf6f83d8a3857fab8fb7e561877c`.
- Exact-head push and PR workflows must complete before this correction is marked verified. No local execution or Windows runtime verification is claimed.
- Paper-only sizing; caller-supplied tick metadata remains unauthenticated. PR #27 remains draft/open/unmerged; `main` untouched. No live orders, provider credentials, paid resources or billing.


## Dec 15 — IPO / new-listing diligence checklist

- Added a deterministic IPO prospectus-review endpoint at POST /api/v1/trading-intelligence/ipo/diligence, separate from secondary-market equity signals.
- It reports required-field disclosure coverage, missing fields and explicit review flags for supplied negative revenue growth, negative EBITDA margin, elevated debt/equity, short promoter lock-up and low fresh-issue share.
- The coverage value is field completeness only, not issuer quality, valuation or expected listing return. All inputs are labelled USER_SUPPLIED_UNVERIFIED.
- The endpoint always abstains with trading_decision=NO_TRADE; no listing-gain prediction, live market data, filing parser or broker execution is claimed.
- Added API tests for complete checklist, missing fields, risk flags, invalid offer range and strict rejection of unknown fields; added the test to Core Validation.
- Added docs/IPO_NEW_LISTING_DILIGENCE.md.
- Commits: module f6ab5f5; API 16ca798; tests 0c56a6c; docs 59a08a0; CI inclusion 9b6eeb5.
- **Verification:** implementation committed; exact-head Actions results must pass before this tranche is CI-verified. No local test execution is claimed.
- EPO remains unresolved; equity, IPO and options remain separate scopes.


### IPO strategy registry integration — Dec 15 follow-up

- The existing IPO_NEW_LISTING registry entry is now marked implemented_limited and points to the prospectus-field checklist. Official prospectus ingestion, allocation/listing calendar, lock-up feeds and issuer verification remain provider-required.
- Registry commit: 108ebe32ac014dc90a61ec68a3c1f7dded04d9fa.
- The new Core Validation workflow explicitly includes tests/test_ipo_diligence_api.py. Exact-head push and pull_request runs have been created for the implementation head; final documentation head verification remains pending.

- Follow-up hardening: numeric IPO request fields now use strict finite-number validation so JSON booleans cannot be coerced into financial values; regression added for boolean issue size. Commits 90d7cee and b8bbd73. Exact final head CI pending.


## Dec 15 — historical probability calibration diagnostics

- Added a deterministic calibration evaluator for aligned historical binary forecasts: Brier score, log loss, base-rate Brier skill, equal-width reliability bins and sample-weighted expected calibration error.
- Added `POST /api/v1/trading-intelligence/calibration/evaluate` with strict aligned sample limits (20–10,000), finite [0,1] probabilities, strict integer 0/1 outcomes and bounded bin count.
- Exact 0/1 forecasts are clipped only for finite log-loss; original values are retained for Brier and reliability calculations. One-class samples return null Brier skill rather than NaN.
- Tests cover perfect forecasts, baseline skill, one-class samples, probability=1 final-bin inclusion, empty bins, invalid booleans/floats/non-finite values and mismatched samples.
- Documentation: [Historical probability calibration diagnostics](PROBABILITY_CALIBRATION_DIAGNOSTICS.md).
- **Status:** committed; exact-head GitHub Actions must pass before this tranche is marked CI-verified. No local test run is claimed.
- **Limitations:** caller-supplied forecasts/outcomes; chronological out-of-sample alignment cannot be authenticated; no confidence intervals, calibration transform, regime-conditional calibration or profitability claim. This endpoint is descriptive only and never authorizes an order.


## Dec 16 — probability calibration sampling uncertainty

- Added two-sided 95% Wilson score intervals to every non-empty reliability bin in `trading_intelligence/calibration.py`; empirical observed frequency is now accompanied by finite-sample uncertainty.
- Added regressions for a sparse one-success bin and the all-zero/all-one boundaries. Updated `docs/PROBABILITY_CALIBRATION_DIAGNOSTICS.md` with interpretation limits.
- Commits: implementation `f03bf9fd5cf22eef289cb32af58699a0a5830fe1`; tests `dc4b254b7c76bdf1c1925514bfdf1ec5d69b4e0b`; feature documentation `a7e91a65ad242092025be75faf0d33f281fa7d88`.
- Exact latest feature head: `a7e91a65ad242092025be75faf0d33f281fa7d88`. Immediate push and pull_request workflow lookups returned no runs. **Implemented and regression tests committed; CI pending; not verified.** No local execution is claimed.
- Wilson intervals assume independent Bernoulli observations; they do not correct serial dependence, regime shifts, repeated model selection, overlapping labels or multiple testing. Inputs remain caller-supplied and chronology is not authenticated. This diagnostic never authorizes an order.


## Dec 16 — minimum net reward-to-risk abstention gate

- Added optional `minimum_reward_risk_ratio` to the deterministic portfolio risk-budget API. The ratio uses net expected edge after estimated costs divided by stop-risk distance, including the configured adverse stop-execution reserve.
- Candidates below the configured floor fail closed as `NO_TRADE / REWARD_RISK_BELOW_MINIMUM`; results expose the risk-distance basis points and ratio. Default threshold is zero for backward compatibility.
- Unit/API regression tests cover threshold decisions, finite bounds and schema propagation.
- This is a heuristic screen on caller-supplied edge/cost assumptions, not calibrated expectancy or live-order authorization. It does not replace portfolio correlation, exchange margin, option payoff, funding, taxes or settlement controls.
- Code, tests and documentation are committed on the working branch. Exact-head Actions must pass before this tranche is marked verified. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 16 implementation — integrated pairwise correlation abstention

- Added optional `max_absolute_correlation` to `POST /api/v1/portfolio-risk/correlation-preview`.
- The same holdings-plus-candidate snapshot is now screened by the deterministic pairwise correlation guard. Both positive and negative high-magnitude correlations count as concentration; malformed, missing, asymmetric or non-positive-semidefinite matrices fail closed rather than imputing zero.
- A blocked pair returns `NO_TRADE / PAIRWISE_CORRELATION_LIMIT` with the blocked pair evidence. The endpoint remains preview-only: zero orders, live execution false.
- Regression tests cover a highly negative correlated candidate, missing pair data, and boolean thresholds.
- Implementation commits: API `d22bec8db67da68711e144c2acc31cff7ea1fd9a`; tests `a897497718d47c48c35eb4b1af4305580fb3de37`; candidate-inclusion correction `a0de17320065bdc2996b358be6f435d1de430ebe`.
- Status: implemented and committed; exact-head CI not yet returned at the time of this update. No local test run is claimed.
- Boundary: correlations remain caller-supplied, timestamp freshness is caller-asserted rather than authenticated, and this preview is not atomically enforced by paper-order placement or a live broker.


## Dec 16 — reusable pairwise correlation threshold

- Extended `assess_portfolio_volatility` with an optional strict `max_absolute_correlation` threshold. It reports blocked pairs and returns `NO_TRADE / PAIRWISE_CORRELATION_LIMIT` when a proposed candidate breaches the absolute-correlation threshold, including strongly negative pairs.
- Existing portfolio pair breaches are reported when evaluating the book without a candidate. Equality to the threshold is allowed; omission preserves prior behavior.
- Added regressions for positive/negative candidate pairs, exact-threshold behavior and invalid/boolean/non-finite thresholds.
- This helper is deterministic and caller-data-only; it does not authenticate correlations or reserve risk atomically for a paper order. Exact-head CI is required before verification.


## Dec 16 CI repair — correlation API missing-pair regression

- Recovered the actual PR head before this run: `330145f129dadd44ffe4852cc557a840a570626b` (draft/open/unmerged, base `main`). This supersedes earlier conversational head assumptions.
- Exact-head push Core Validation #2803 and Full Python Regression #2640, and PR Core #2805 / Full Python Regression #2642, failed on one assertion in `tests/test_correlation_risk_api.py`. The test omitted the AAA/BBB matrix entries, so the API correctly rejected the incomplete row with `correlation row AAA must contain every portfolio symbol`; the test incorrectly expected the error text for a present-but-null coefficient.
- Corrected the missing-pair assertion and added a separate explicit-null-pair regression, which continues to require the numeric-value validation error. No production guard behavior was weakened.
- Test commits: `8b0ae684de3f5929aaf01ef48ed127be96f9ccd9` and `8e7e3c13709d2fabd73601b01a2ec0627dac4826`.
- Exact-head Actions must be checked on the resulting branch head. The pre-fix failures remain evidence for the old SHA only; this repair is not verified until Core Validation and Full Python Regression (push and PR events) pass.
- No local execution is claimed. The correlation estimates remain caller-supplied and unauthenticated; the endpoint is preview-only and does not atomically reserve paper-order risk. No live execution, provider keys or paid resources.


## Dec 16 — preserve concurrent portfolio abstention causes

- The correlation preview now preserves all independently detected NO_TRADE causes in `no_trade_reasons` instead of allowing a later pairwise-correlation screen to overwrite a stale-market-data reason.
- The primary `reason` remains the first fail-closed cause encountered; the complete ordered list is additive and backwards-compatible.
- Added an API regression combining a stale candidate observation with an over-limit absolute correlation (including a strongly negative pair). It asserts both causes remain visible, the primary stale-data reason is retained, and no order/live execution is created.
- Code/test commits: `42c24a1fcb683edb40b8906f4464d60c9613d24b`, `9949bbbc6feed26618c59f7187ef40db7889956f`.
- Status: implemented and regression added; exact-head CI is pending. No local test execution or runtime verification is claimed.
- Boundary: correlation inputs and timestamps remain caller-supplied and unauthenticated; this endpoint is preview-only and is not an atomic paper-order correlation reservation.


## Dec 16 implementation — independent correlation-snapshot freshness

- `POST /api/v1/portfolio-risk/correlation-preview` now accepts `correlation_observed_at` and bounded `max_correlation_age_seconds` independently of the candidate quote's `observed_at`.
- Pairwise correlation screening abstains with `CORRELATION_FRESHNESS_UNVERIFIED` when its own timestamp is absent and `CORRELATION_ESTIMATES_STALE` when older than the configured limit. A recent quote timestamp can no longer refresh an older correlation matrix.
- Preserves simultaneous pairwise, market-data and volatility abstention reasons in `no_trade_reasons`.
- Regression tests cover missing and stale independent timestamps; existing pairwise threshold tests now provide an independent timestamp.
- Commits: API `d8cea45`, tests `d9b6e2e`, docs `ebd92d6`.
- Exact-head CI and test execution remain pending; this change is implemented but not yet verified. Timestamps are caller-asserted, not authenticated feed provenance. This remains a preview, not atomic order admission; no orders or live execution.


## Dec 16 — IPO primary-market taxonomy implementation

- Added PRIMARY_MARKET as a distinct, non-directly-tradable instrument domain; ordinary EQUITY now lists CASH_SHARE only. IPO offerings and new-listing allocations require offer-band, prospectus, subscription, allotment/listing-date, lock-up and use-of-proceeds metadata.
- Moved the ipo_new_listing strategy's asset-class mapping to PRIMARY_MARKET. Equity cash-share trading, IPO diligence and listed OPTIONS remain separate categories; EPO is still unresolved.
- Regression coverage: tests/test_trading_primary_market_taxonomy.py. Core Validation explicitly runs this test module.
- Commits: catalog `25ef06a`, test `773ee48`, CI wiring `20b2405`, documentation `3d1f2d4`, strategy mapping `e06eea7`, test correction `2fd93e0`, docs correction `6c8a38fb787d2214aeb21d787e1574ea8124b7e8`.
- Status: implemented and CI-wired; exact-head Actions and test outcome pending. No local test execution or Windows runtime verification is claimed. This taxonomy does not imply IPO allocation access, official filing ingestion, or a listing signal.


## Dec 16 — exact-head verification reconciliation (2026-12-16T10:04:45+05:30)

- Verified live branch ref `work/finai-completion-research` at `a8813fdcfb87c9a67f4356103b8d6eba22804cff` (parent `4dae0ef9a0f30d08fa11fc76ea2b2b5df75efadd`), PR #27 base `main`, open/draft/unmerged.
- Exact-head pull-request workflows all succeeded: Core Validation #49710023423 (backend-keyless, RAG-keyless, Windows launcher parse, frontend build); Full Python Regression #49710023520; Knowledge Substrate #49710023366; Research Schema #49710023453; Concept Bottleneck #49710023466; Agent Skills #49710023569.
- Exact-head push workflows all succeeded: Core Validation #49710016300 (same four jobs); Full Python Regression #49710016392; Knowledge Substrate #49710016335.
- This verifies the IPO/PRIMARY_MARKET taxonomy and its test as included at this exact head. It does not mean every feature in the overall product scope is complete.
- Windows launcher parse is not an interactive Windows 11 runtime smoke test. External market feeds, authenticated point-in-time data, exchange contract metadata, live arbitrage, hosted inference capacity/failover, broker integration and user-machine Windows testing remain outstanding or externally gated.
- Live brokerage remains disabled; no paid resources or credentials were used. The PR remains draft/open/unmerged and `main` remains untouched. User-confirmed completion deadline: 2026-12-20 (IST).


## Dec 16 — exact-head CI verification: `19738d9d869822faabced353d3a8dc9b07dddf39`

The documentation reconciliation commit currently at the PR head has completed all returned GitHub Actions workflows on both push and pull-request events.

- Push Core Validation #49719560554 — success.
- Push Full Python Regression #49719560537 — success.
- Push Knowledge Substrate Research #49719560639 — success.
- PR Core Validation #49719566681 — success.
- PR Full Python Regression #49719566770 — success.
- PR Knowledge Substrate Research #49719566665 — success.
- PR Research Schema Checks #49719566693 — success.
- PR Concept Bottleneck Research #49719566683 — success.
- PR Agent Skills Validation #49719566666 — success.

This verifies the repository's configured CI workflows against this exact head. It does not constitute an actual Windows 11 interactive run, validate real market feeds/provider credentials, or prove trading profitability or broker safety. Paper trading remains simulation-only and live brokerage execution remains disabled.

PR #27 remains draft/open/unmerged; `main` remains untouched. No paid resources, live orders, or credentials were used.


## Dec 16 — fail-fast OHLC candle validation at API boundary

- The Trading Intelligence API's Pydantic `Candle` model now rejects internally inconsistent OHLC ranges before analysis/scanner engines run: high must be at least open, close and low; low must be at most open, close and high.
- This moves malformed-candle handling to the HTTP validation boundary (422) rather than relying on downstream engine exceptions. The direct engine's existing OHLC consistency guard remains in place as defense in depth.
- Added an API regression using the keyless FastAPI TestClient to assert malformed candles receive HTTP 422 with the OHLC validation reason.
- Implementation commit: `6a4d5f253eb72ebf76936557c2c971ba3229aa88`; regression commit: `be719d53e927679b223158972defb5023d3e1bd6`.
- Status: code and regression committed. Exact-head Actions for the current branch head `be719d53e927679b223158972defb5023d3e1bd6` were requested; do not mark CI-verified until those runs complete. No local test execution or Windows runtime verification is claimed.
- Boundary: this validates candle geometry, not market-data authenticity, timestamp provenance, point-in-time universe integrity or execution quality.


## Dec 16 — scanner kill-switch input hardening

- The scanner API now uses Pydantic `StrictBool` for `kill_switch_active`. JSON strings such as `"false"`/ `"true"` and numeric 0/1 are rejected with HTTP 422 rather than being coerced into a safety-control state.
- Added an API regression covering string/numeric coercion rejection and the explicit JSON boolean `true` path. The positive path asserts a portfolio-level `NO_TRADE`, zero selected candidates and the `PORTFOLIO_KILL_SWITCH_ACTIVE` reason.
- Code commit: `ba53062bc9cc37a8e777c729f1bc6f24f5c7f22b`; test commit: `881f29e9a35543fea28d9b4770a0c34c92bd1ada`.
- Exact-head CI is triggered by the branch commits; results must be checked against the final documentation head before this tranche is marked verified. No local execution is claimed.
- This is input-schema hardening only. Scanner portfolio state remains caller-supplied; it does not replace ledger-derived kill-switch persistence or atomic order admission. No live orders.


## Dec 16 — strict event-context evidence booleans

- The strategy suitability API now uses strict JSON booleans for `event_context_required` and `event_context_available`. Pydantic's coercive `bool` parsing previously allowed strings such as `"false"` and integers such as `0/1` to be silently interpreted as evidence flags.
- The fields now use `StrictBool`; omitted fields retain their safe defaults, while explicit strings, numbers and `null` are rejected with HTTP 422.
- Regression tests cover both fields across string/number/null inputs and all meaningful explicit boolean combinations, including required-but-unavailable event context abstaining with `NO_TRADE`.
- Implementation: `31a6138668b591148b4ba41c5cdb2180449f4164`; tests: `7f51d19f90cd36f8cf3fe94bfe0cb9db971498c9`.
- **Verification:** committed to the draft PR branch. Exact-head CI lookup has not yet returned runs for the latest test commit; do not mark this tranche CI-verified until the exact SHA's Core Validation and Full Python Regression (and other required PR workflows) pass.
- Boundary: these are caller-supplied context-availability flags, not proof that an event/news provider is configured, complete, timely or trustworthy. The endpoint remains research/suitability screening, not an order authorization path. No provider keys, paid services, live feeds or brokerage execution.


## Dec 16 — event-context freshness gate

- Strategy suitability now requires timezone-aware `event_context_observed_at` whenever event context is both required and caller-declared available. Default maximum age is 900 seconds (bounded to 24 hours).
- The endpoint independently checks age against server UTC time; stale observations and timestamps more than 30 seconds in the future are treated as unavailable and cause the event-required strategy to abstain.
- Response exposes caller availability, observation time, computed age, freshness and an explicit `source_authenticated: false` marker. This does not authenticate the source, prove news coverage/completeness, or validate an event's truth.
- Added API regressions for missing timestamps, stale/future evidence and bounded age configuration; existing boolean coercion tests remain.
- Code: `fcc0abbfaa8c3249146847bf13124d288f764244`; tests: `d1f7735b5aa56fdb303db220ee402e3ee0898adb`.
- Exact latest head at documentation time: `d1f7735b5aa56fdb303db220ee402e3ee0898adb`. CI must be checked on this exact SHA; no pass is claimed here.
- Scope: research suitability only. Scanner state remains caller-supplied; this is not feed authentication, order authorization or live event ingestion. No provider keys, paid services or live orders.


## Dec 16 — probability-calibration API contract coverage

- Added keyless FastAPI integration regressions for `POST /api/v1/trading-intelligence/calibration/evaluate`: a balanced 20-observation fixture checks the returned Brier/ECE diagnostics and historical-only/broker-disabled semantics; malformed sample alignment, boolean probabilities and non-binary outcomes must return HTTP 422.
- Test commit: `8738f9bd38c643eb518cecb7171f43ae0e994c16`.
- API-contract documentation commit: `154b03200fcf0867f86f29c5f5ee739f9e3cbf64`.
- Exact current head at this note: `154b03200fcf0867f86f29c5f5ee739f9e3cbf64`. No exact-head Actions runs had appeared at the time of the check; this tranche is committed but **not yet CI-verified**. The repository's test runner is not available through the GitHub connector, so no local execution is claimed.
- The endpoint measures supplied historical forecasts; it does not fit/apply a calibrator, authenticate timestamps or prove forecasts are out-of-sample. No signal, order authorization, live feed, provider key or paid service is introduced.


## Dec 16 — trading catalogue referential-integrity guard

- Added `tests/test_trading_catalog_integrity.py` to assert unique asset/strategy/style IDs, closed references between strategy asset classes and styles, valid coverage statuses, and closed strategy references from each style.
- Added explicit regression assertions that IPO/primary-market instruments remain non-directly-tradable, options remain a separate instrument class, EPO stays unresolved, and live brokerage/scalping execution/realtime arbitrage remain disabled.
- Included the new test module in the Core Validation workflow so registry drift fails CI rather than silently reaching the UI/API catalogue.
- Commits: test `c93572f13fa3f3b2a73c680b39977fbf9e863ad9`; CI integration `9c36f038bb8f4a36e06c2ed8b2c681f252d9ea30`.
- Current branch head after this note: pending commit. Exact-head CI must pass before this tranche is marked verified; no local test execution is claimed.
- This is a catalogue integrity guard, not evidence that every listed strategy is implemented or profitable. Provider-required and research-only statuses remain unchanged.


## Dec 16 — preserve unresolved literal scope terms in API catalogue

- The trading catalogue now exposes the literal user terms `stair` and `STAI` under `unresolved_terms`, alongside the already-unresolved `EPO`.
- No silent acronym expansion is made. The catalogue explicitly distinguishes the literal `stair` spelling from the paper-faithful STAIR research scope already tracked elsewhere; equivalence is not assumed.
- Added a regression test requiring all three terms to remain present and the ambiguity to remain explicit.
- Implementation commit: `a64423651b4f9ecc71074fc3833dd6435ae8a502`; regression commit: `4fc05c9bcd9826907fbf33e69af03ec033a4a8a8`.
- Core Validation already includes `tests/test_trading_catalog_integrity.py`; no workflow edit was needed.
- Exact-head Actions for this follow-up must be checked before verification. No local test execution is claimed.


## Dec 16 — persistent saved Portfolio workspace UI

- Integrated a React workspace into the Portfolio tab using the existing typed SQLite holdings API: list, create, edit, delete and refresh.
- Manual values are explicitly identified as user supplied; market value is only quantity × manually entered price. The workspace does not claim live quotes or broker synchronization.
- Saved holdings remain separate from the paper-trading ledger; deleting a manual holding does not change paper orders/history.
- Component and responsive styles: `frontend/src/components/SavedPortfolioWorkspace.tsx`, `frontend/src/components/SavedPortfolioWorkspace.css`; app integration in `frontend/src/App.tsx`; typed API client methods were committed at `81dbd97ecf278ff93fc68d77edb6e2dc61afe661`.
- Existing backend CRUD/validation tests: `tests/test_portfolio_workspace_api.py` and `tests/test_portfolio_workspace_store.py`. No frontend component-test framework is configured; TypeScript/Vite CI build is the available automated UI contract. Windows browser/runtime remains unverified.
- UI commits: `4a71e550cafc3adabab211cfca826d84f18db1fc` (component), `a623e21645abbb9385c26bc244ba0bf53f0960bc` (styles), `a9f7099ea7c86b82494726ddcaeb4a13be9366d1` (Portfolio tab integration). Documentation commit follows.
- Exact UI integration head had no PR-event runs returned at first lookup; push Knowledge Substrate run `49860896051` was queued. This tranche is implemented/integrated but not yet exact-head CI-verified. No local browser test is claimed.


## Dec 17 — saved Portfolio workspace frontend CI repair

- Exact preceding head `260cf15e970a5527c7963e3c8f4a9ecc70f53135` passed Full Python Regression and Knowledge Substrate on push and PR events, but Core Validation failed at the frontend TypeScript build.
- The build error was a missing closing brace in the edit-draft object literal in `frontend/src/components/SavedPortfolioWorkspace.tsx` (TS1005 at line 17). Backend-keyless, RAG-keyless and Windows launcher parse jobs passed.
- Fixed the syntax-only defect in `43657851f88a513939d44048091e4725ad44cfe4`; no feature behavior was changed.
- Exact-head Actions on `43657851f88a513939d44048091e4725ad44cfe4`: push Knowledge Substrate passed; push Core Validation and Full Python Regression were in progress at lookup. PR Core/Full Regression/Knowledge and Research Schema were queued/in progress. This head is not yet fully CI-verified.
- The saved Portfolio workspace is implemented in React and backed by the local SQLite holdings API; values are user-entered, not live quotes. No frontend component-test runner or Windows interactive browser test is currently claimed.
- PR #27 remains draft/open/unmerged; `main` untouched. No live trades, provider credentials, paid services or billing.


## Dec 17 — saved Portfolio valuation summary

- Added a deterministic summary API for locally saved manual holdings and connected it to the Portfolio UI.
- The summary reports user-supplied market value, known-cost-basis P&L, cost-basis coverage, and asset-class/sector allocations.
- Missing cost basis is excluded from P&L and shown as incomplete coverage; no zero-return assumption is made. Currency is explicitly assumed INR; no FX, live pricing, broker reconciliation, tax, fee, corporate-action or derivative-margin treatment is claimed.
- Backend analytics/API, typed frontend client, summary panel and responsive styling are committed. Regression tests cover partial basis, empty holdings, boolean/non-finite inputs and API persistence.
- **Status:** implemented and integrated; test cases committed; exact-head CI pending. Browser and Windows runtime remain unverified.
- **Current PR head after this tranche:** see PR #27 live head; do not use a prior SHA as verification evidence.


## Dec 17 — saved portfolio summary regression correction

- Added a deterministic saved-holdings summary: user-entered INR-assumed valuation, cost-basis coverage, P&L only for known cost basis, and asset-class/sector allocation. It is integrated into the saved Portfolio workspace; it does not fetch prices or reconcile a broker.
- Exact-head Full Python Regression initially failed one assertion because the test expected the phrase `quantity or price`, while the domain validator correctly emitted the more specific `quantity and price must be numeric, not boolean`. Core Validation and Knowledge Substrate passed on the prior head; Full Python Regression failed only at `tests/test_portfolio_workspace_analytics.py::test_summary_rejects_boolean_and_non_finite_valuation_inputs`.
- Corrected the test expectation to match the established validation message without weakening validation or changing runtime behavior. Fix commit: `9e29324f98ac38c1ac547a4deefba264c0a4f8a2`.
- The fix is committed; exact-head CI is pending and must pass before this tranche is marked verified. No local Windows/browser execution is claimed.
- Limits remain: prices and labels are user-supplied, all values are assumed INR, no FX conversion, live feed, fees/taxes/corporate actions, derivatives margin or broker reconciliation.


## Dec 17 — inclusive drawdown circuit breaker in shared suitability gate

- The shared `evaluate_suitability` helper now fails closed when current drawdown is **at or above** the configured maximum. Reaching the configured limit is a circuit-breaker event, not a candidate that may continue because the threshold was not strictly exceeded.
- Both current and maximum drawdown inputs are constrained to the finite 0–100 percent domain; booleans are not accepted as numeric values.
- Added regressions for exact equality at 0%, 5%, 10% and 100%, just-below-limit eligibility, out-of-domain and non-finite values.
- Added `tests/test_strategy_suitability_gate.py` to Core Validation so this shared gate is covered by the focused backend CI selection as well as the full Python regression.
- **Status:** code, tests, docs and CI selection committed. Await exact-head Actions before marking this tranche CI-verified. No local test execution is claimed by the GitHub connector.
- **Boundary:** kill-switch and drawdown are still explicit caller-supplied inputs; this does not create a persistent kill-switch service or derive authoritative drawdown from the portfolio ledger. The result is a paper/research suitability decision, never live-order authorization.

 
## Dec 17 — saved Portfolio label concentration

- Added asset-class and sector HHI diagnostics, effective group count and largest label to the manual-holdings summary; integrated the typed API response into the React Portfolio workspace.
- Regression cases cover an 80/20 allocation (HHI 0.68), effective group count and empty portfolio null semantics.
- Descriptive only: not correlation-adjusted risk, issuer look-through or an order gate. Values and labels remain manual and INR-assumed.
- Exact-head CI pending; no local test or Windows interactive run is claimed.


## Dec 17 — zero-value portfolio concentration abstention

- Concentration summaries now abstain when classified holdings exist but aggregate market value is zero. They preserve the observed group count while returning null largest-group, allocation, HHI and effective-group metrics; HHI=0 would otherwise misleadingly imply perfect dispersion.
- The summary now calculates each allocation group once and reuses the same snapshot for both the allocation and concentration response.
- Added a regression for multiple zero-priced holdings across asset classes and sectors.
- Commits: implementation `ac04d3481d4c9e70ebd353648e597046f7397e73`; regression `6f16f46f7bb42de43d13fcfabffe309209fc299a`.
- Status: implemented and regression committed; exact-head CI for the final documentation head is pending. No local execution is claimed.
- Boundary: concentration remains based on manually supplied labels and INR-assumed values. It is not issuer look-through, correlation-adjusted risk, a portfolio risk limit or an order gate.


## Dec 17 — strict paper-ledger instrument identifier validation

- Centralized paper-ledger symbol normalization in `PaperTradingLedger._normalize_symbol`.
- Public order, stop, multiplier, mark and instrument-classification paths now reject non-text values instead of coercing booleans, numbers or containers into plausible symbols.
- NFC normalization is applied consistently; invisible/control/format characters and invalid identifier characters are rejected.
- Added `tests/test_paper_trading_symbol_validation.py` for non-text coercion, unsafe identifiers, canonicalization and public entry-point behavior.
- Status: implementation and tests committed; exact-head CI pending. This does not authenticate symbols against an exchange instrument master or validate venue-specific lot/tick/contract metadata.


### Dec 17 follow-up — strict paper stop-risk symbol identity

- The pure stop-risk aggregator previously coerced arbitrary values with `str(...)` and accepted any non-empty ticker text. It now requires text, normalizes Unicode to NFC, rejects control/format/surrogate/line-separator characters, and enforces the same bounded ASCII ticker alphabet used by the paper ledger.
- This prevents booleans/numbers/containers and visually deceptive or unsupported identifiers from creating inconsistent duplicate-position buckets in a risk calculation.
- Regression coverage: non-text inputs, separators, invisible/control characters, length boundary and canonically equivalent Unicode spellings.
- Commits: implementation `2994dc73b49488c363a588c9bb135beb1f26b828`; tests `987eeb8123b9afa4e330f006ed19bfb7ab932e52`.
- Status: implemented and committed; exact-head CI must still complete. No local execution or Windows runtime test is claimed.
- This is input-integrity hardening only. Stop-risk remains a long-only paper estimate and does not model gaps, slippage, fees, taxes, FX, liquidity or authenticated contract specifications.


- Follow-up correction: tightened the regex end anchor and changed the regression fixtures to contain actual Python Unicode/newline escape sequences (rather than literal backslash text). Corrective commits: `7b102c6b03c77c108ab0265fff18d9f43922449b` and `8f30ddb503ffd0e55261e9149d7d571c9bd75178`. Current head after this correction is recorded in the PR update; CI lookup is pending.


- Compatibility correction: symbol validation now mirrors the paper ledger's Unicode alphanumeric plus `._-` policy after NFC normalization, so the canonical-equivalence regression is meaningful while controls and separators remain rejected. Commit: `7576af221ca231571e8296541a76b7a2d4ae90ff`.


## Dec 17 — stop-risk module syntax repair

- Exact-head CI on parent `51eeecf50b6cc0b8a7882d33160a17cc69973d64` exposed a Python collection blocker in `paper_trading/stop_risk.py`: a stale regex declaration referenced an unimported name and a trailing unmatched brace caused `SyntaxError` at line 118.
- Removed the unused regex declaration and unmatched trailing brace. No risk formula or acceptance rule was changed.
- Fix commit: `41fc2994e39e8523409212b046b50838633a8538`.
- Exact-head Actions lookup for this fix currently returns no push or pull_request runs. Treat as committed, **not yet CI-verified**; no local test execution is claimed.
- Prior parent-head failures: Core Validation backend-keyless and Full Python Regression test collection. Frontend build, Windows launcher parse, RAG keyless, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills jobs passed on the same parent SHA.


## Dec 17 — bounded paper-ledger numeric inputs

- The shared paper-ledger Decimal parser now rejects bool/null, representations over 64 characters, more than 40 significant digits, exponents outside -40..30 and adjusted magnitudes outside -40..30 before money/quantity arithmetic.
- Added `tests/test_paper_ledger_decimal_bounds.py` for extreme strings/exponents, excess precision and normal fractional orders.
- Implementation commit: `f6fdd242034f6c3f7e633de24e37da0fc8a4dcb6`; regression commit: `2f2a1bda094145e63bf16bbec77f7ac2bcdc8ff8`; rationale: `docs/PAPER_LEDGER_NUMERIC_INPUT_BOUNDS.md`.
- **Exact-head CI pending.** No local test execution is claimed. This is input hardening, not broker or production verification.


## Dec 17 — suitability strategy identifier hardening

- The deterministic suitability gate now rejects strategy identifiers longer than 128 characters and identifiers containing Unicode control, formatting or surrogate code points. This prevents newline/bidi/control-bearing identifiers from being reflected into decision payloads and downstream audit surfaces.
- Ordinary bounded Unicode identifiers remain supported; this is validation only and does not change strategy ranking or trade eligibility.
- Regression coverage: newline, bidi-format control, excessive length, and valid Tamil identifier.
- Commits: implementation `8e975a5395d7b7b4b17f5997668522c3bd5291d1`; tests `8971deca0d5432f19908e174dec901e80b0ab49d`.
- Exact current PR head: `8971deca0d5432f19908e174dec901e80b0ab49d`. At first exact-SHA lookup, push and pull_request workflow lists were empty and combined status had no contexts. **CI pending / not verified; no local test execution is claimed.**
- Scope boundary: this hardens a deterministic screening identifier only. It does not validate caller-authenticated market data, prove strategy edge, or authorize paper/live orders. Live brokerage remains disabled.


## Dec 17 — suitability arithmetic overflow abstention

- Hardened the deterministic strategy suitability pipeline against finite numeric inputs whose derived arithmetic overflows IEEE-754. Non-arbitrage candidates now return an explicit `NO_TRADE` reason (`NET_EDGE_ARITHMETIC_OVERFLOW`) with finite response metrics rather than leaking Infinity into API JSON.
- Two-leg arbitrage now validates derived net/gross edge, fees, funding and VWAP values before publishing them; arithmetic overflow returns `ARBITRAGE_ARITHMETIC_OVERFLOW` and cannot become a reviewable candidate.
- Added regressions for extreme finite edge/cost inputs and extreme finite two-venue quotes; both assert abstention and finite output metrics.
- Commits: implementation `e54bd3877e50bc27eeedf24d4be73d4f2e702762`; tests `b64e3cb311187b614945377ecc308865d6e5a792`.
- **Verification:** awaiting Actions on the final documentation head. No local test execution is claimed. This is arithmetic/input robustness, not evidence of market edge, authenticated feeds, execution realism or broker authorization.
- Live brokerage remains disabled; PR #27 remains draft/open/unmerged; `main` untouched.

## Dec 17 — large paper stop-risk total serialization

- Fixed final Decimal serialization in `paper_trading/stop_risk.py`: bounded portfolio totals are now quantized under the helper's explicit precision context instead of the process-wide default precision.
- Regression coverage: `tests/test_paper_stop_risk_large_total.py` checks a valid 30-digit risk total and verifies the ambient Decimal context is unchanged.
- Implementation commit: `98cc6fb488e016567f7ec335793c61763a350095`; regression commit: `e93e42e6462741d59db2ca115bd8983f7de918f1`.
- **Status:** committed; exact-head CI pending. No local test execution or Windows runtime verification is claimed.
- Boundary: this remains a long-only paper estimate in INR. It does not add FX conversion, short exposure, gap/slippage, borrow, margin or authenticated instrument metadata.

## Dec 17 — active paper stop-budget multiplier integrity

- Prevented lowering a user-supplied contract multiplier while the aggregate paper stop-risk budget is active. A lower multiplier directly reduces modeled risk without reducing exposure, so it could otherwise make an over-budget position appear compliant.
- Downward correction now requires explicitly disabling the paper stop-risk budget first; multiplier increases remain subject to complete-snapshot and projected-budget checks.
- Updated regression `tests/test_paper_stop_risk_budget.py` to assert rejection and unchanged risk while enabled, then verify an explicit disable permits correction.
- Updated `docs/PAPER_STOP_RISK.md` with the policy and limitations.
- Commits: implementation `e0af2aff038574db0042f4eb0bd78d0e2c06cc32`; regression `5f5059b87497768614ac989c40e7cf07ddaf83b0`; documentation `f8992a46426590a73f889478cb571e52e970273c`.
- **Verification:** exact-head CI for the subsequent handoff-matrix commit is required; no local repository test execution is claimed.
- Boundary: multiplier values remain user supplied, not authenticated exchange contract specifications; this does not add broker margin, lot-size or settlement validation.


## Dec 18 — paper stop-risk position lifecycle regression

- Added `tests/test_paper_stop_risk_position_lifecycle.py` covering a protected BUY, partial SELL, full close and re-entry at a new cost basis.
- Confirms partial reductions preserve the position's stop and recompute aggregate risk from the reduced quantity; a full close removes stop/contract lifecycle metadata; re-entry must establish a fresh stop rather than inheriting the old one.
- Test commit: `263ce6556c0d6b25da81272f74afda5fc99b407a`; expectation correction: `b1aafe29c6f0458056761c7d5173bc2fc118c5f9`.
- Exact-head GitHub Actions lookups for `b1aafe29c6f0458056761c7d5173bc2fc118c5f9` currently return no push or pull_request runs and no status contexts. **CI pending / not verified.** No local test execution is claimed.
- Scope remains local paper simulation with long-only INR stop-risk assumptions; no broker orders or authenticated exchange contract metadata.


## Dec 18 — API-to-SQLite paper stop-risk rollback regression

- Extended `tests/test_paper_stop_risk_budget_api.py` so the over-budget HTTP order rejection carries a client idempotency key and independently inspects the SQLite file after the API returns HTTP 400.
- The regression asserts the initial cash balance is unchanged and that no position, protective stop, order, or idempotency row survives. It also checks the stop-risk status endpoint still reports zero current risk and a within-budget state.
- This complements the direct ledger rollback test by exercising the HTTP route/error mapping and persisted storage boundary together.
- Commit: `745322df3a967172b451b656da25e6225ec57a9b`.
- **Exact-head Actions:** immediately after commit, push and pull_request workflow lookups returned no runs. CI is pending / not yet verified; no local test execution is claimed.
- Scope boundary: paper simulation only, long-only INR stop-risk estimate; user-supplied stops/multipliers are not authenticated market metadata and are not broker orders. Live brokerage remains disabled.

## Dec 18 — recovery after lowering an active paper stop-risk budget

- Added an API regression for lowering the configured aggregate stop-risk budget below an already-open protected position.
- The test verifies that status exposes the unchanged open risk and within_budget=false, a new BUY is rejected, a risk-reducing partial SELL remains available, and the budget returns within limits only after the persisted quantity/risk actually falls.
- Commits: API regression `e99f77964554adf589255cfeb3f26f092c8b17ca`; behavior documentation `acac6dbce56e794a2b1dc4958e4dc5a9df5fa3d3`.
- Current matrix update is committed separately. Exact-head push and pull_request Actions must complete successfully before this tranche is marked CI-verified; no local execution is claimed.
- Boundary: this remains the local paper ledger's long-only INR stop-risk model. It does not establish exchange-authenticated contract data, short/options/margin/FX risk or live execution.


## Dec 18 — free-tier market-data licensing guardrails

- Extended the informational provider catalogue with explicit licensing fields for Market Data, Marketstack and Alpha Vantage: free-plan scope, commercial-use status, redistribution status, provider terms URL and adapter policy.
- The API deep-copies nested licensing metadata as well as lists; regression coverage verifies clients cannot mutate the module-level catalogue through a response object.
- Updated `docs/MARKET_DATA_PROVIDER_OPTIONS.md` with the provider-published 2026-12-18 terms snapshot and the rule that free API access is not a redistribution grant. Sources include official provider pricing/terms pages.
- Commits: catalogue `d51c07a98a8d92ecc094e45194dfcbb153d35368`; API regression `2e9f238a25b5467374252ca1e86f43e0629da93e`; licensing/selection documentation `e7bbc273665e8a985e6a3b04534e54a9fa48b341`.
- **Exact current code/doc head:** `e7bbc273665e8a985e6a3b04534e54a9fa48b341`. Exact-head push and pull_request workflow lookups returned no runs at the time of this update; this tranche is committed but **not yet CI-verified**. No local tests are claimed.
- Boundaries: informational catalogue only; no adapter, keys, provider calls, market quotes or license validation. Provider terms can change. Real-time multi-asset feeds and commercial redistribution remain external/licensing dependencies.
- PR #27 remains draft/open/unmerged; `main` untouched; no paid services or live orders.


## Dec 18 — prevent personal market-data keys becoming shared FinAI feeds

- Refined the Market Data provider catalogue to identify the Free Forever plan as personal, non-professional use only. The response now includes explicit no-redistribution wording, single-IP/account-sharing restrictions, account-closure deletion obligations, and direct links to the current redistribution policy and terms.
- Added API regression coverage for these licensing boundaries and their nested response fields.
- Updated provider decision documentation: a personal free key must not be proxied through a multi-user FinAI service, used to seed shared fixtures, or exposed through public APIs/dashboards. The zero-cost shared/demo path remains synthetic data or appropriately licensed user-imported datasets.
- Official terms snapshot: Terms last updated 2026-11-26; redistribution policy and plan limits last updated 2026-10-23; pricing checked 2026-12-18.
- Commits: catalogue `1de8d699c4d9e05bf22c6fd12c4529918c3c43fe`; tests `cfa1c115c9a77ff0c78cebb1bad5f10396e3327e`; provider documentation `0677e0836571ef8fad92c9976981429dbb2fb8bc`.
- Exact code/doc head is recorded by the subsequent handoff-matrix commit. No local tests were executed in this run; exact-head CI must complete before marking this tranche verified.
- This is a licensing/adapter-policy correction, not a provider adapter or live market-data integration. Real-time multi-asset data, redistribution entitlements and exchange-specific rights remain external.

- Alpha Vantage terms refinement: the default grant is personal/non-commercial unless otherwise agreed in writing; its verified OSS/education quota wording does not independently grant redistribution. Catalogue, API regression and provider comparison updated in commits `b41df8197c8e25c96abc2730bd60c9517d545250`, `87816e69f7bf7b77794ec91a8ff8136ea3492322`, `bb3f3d980e0a140c0726e0f7df34044fbb5f8ff5`; handoff matrix update follows.


## Dec 18 — exact-head provider licensing regression correction

- GitHub Actions on parent head `4657a168c9db5be5f109dee80dcda47a6c280321` completed Core Validation, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills successfully. Full Python Regression failed one assertion in `tests/test_market_data_provider_catalog_api.py`: the older test expected `Internal use`, while the provider catalogue correctly returned the stricter current wording `Personal non-professional use only`.
- The run reported **1 failed, 1,859 passed**; this was a stale test expectation, not a production-code failure. Updated that assertion to match the current provider catalogue without weakening the licensing restriction.
- Fix commit: `de581652ed54c9491d64b75597fa4a4d7cf5f734`.
- Exact-head CI for the fix must be checked separately. Until it passes, the full regression remains unverified. No local test execution or Windows runtime verification is claimed.
- Provider terms snapshot is informational only; no adapter, provider key, live quote, redistribution right, or commercial entitlement is implied.


## Dec 18 — second provider licensing assertion correction

- Exact-head Full Python Regression on `9514459267f1d0c056582616253f68464216e619` still failed one stale expectation in `tests/test_market_data_provider_catalog_api.py`: the Market Data redistribution value was intentionally strengthened to an explicit prohibition, but the older test still expected the weaker phrase `Not granted by free plan`.
- GitHub Actions run: [Full Python Regression #2994](https://github.com/unknown-100105/FinAI/actions/runs/50192419173), 1 failed / 1,859 passed. Other PR workflows on that SHA passed: Core Validation #3157, Knowledge Substrate #2827, Research Schema #1629, Concept Bottleneck #1320, Agent Skills #466.
- Updated the stale assertion to test for the explicit prohibition wording, without weakening provider policy. Test commit: `052db6af9731d90a3a0e90346d5c42e93be14016`.
- This correction's exact-head CI is pending; do not mark the full suite green until its next run passes. No local test execution is claimed.
- Provider catalogue remains informational only. Personal free API plans are not shared FinAI feeds; synthetic or appropriately licensed user-imported data remain the zero-cost shared/demo path.

## Dec 18 — paper ledger aggregate-risk rollback regressions

- Added regression coverage for the already-integrated SQLite atomic paper BUY gate: an existing INR 5 stop-risk position plus a proposed INR 3 position is rejected against an INR 7 aggregate budget, with cash, positions and order history unchanged.
- Added a regression proving that widening a persisted protective stop beyond the active budget is rejected and the previous stop remains intact.
- Updated `docs/PORTFOLIO_OPEN_STOP_RISK_GATE.md` to distinguish the ledger-derived allocation preview (advisory, not a reservation) from the atomic stop-risk ceiling enforced during paper BUY transactions.
- Commits: tests `d3194bfeea94d9972e4ad1b392022c0fa3c54b5d`; risk-contract documentation `47bffa411f3d316f96bd871f8c33193a235555c1`.
- Exact branch head at this note: `47bffa411f3d316f96bd871f8c33193a235555c1`. Exact-head CI must complete before this tranche is marked verified; no local test execution is claimed.
- Scope boundary: long-only paper stop-risk only. The candidate allocation preview is not atomically reserved or enforced as a full edge/confidence/margin/correlation order policy. Live brokerage remains disabled; no provider keys, live feeds, paid resources or live orders used.
- PR #27 remains draft/open/unmerged; `main` untouched.

## Dec 18 — browser BYOK licensing boundary

- Rechecked Market Data's official BYOK article, free-account data policy and CORS documentation. BYOK is described for downloadable desktop/mobile clients where data travels directly to the user's device; the provider expressly excludes browser-based web apps and forbids routing user-key responses through developer-controlled servers.
- Free/trial access is at least 24 hours delayed; CORS for localhost/personal dashboards is not redistribution permission.
- Updated `docs/MARKET_DATA_PROVIDER_OPTIONS.md` with the deployment consequence: no browser BYOK implementation and no shared-server use of personal keys. A native downloadable client may evaluate direct-to-device BYOK independently in future.
- Source review: 2026-12-18. This is a licensing/architecture decision only; no provider adapter, key, live quote or legal entitlement is claimed.
- Commits: paper-risk regression tests `d3194bfeea94d9972e4ad1b392022c0fa3c54b5d`; risk-contract doc `47bffa411f3d316f96bd871f8c33193a235555c1`; provider terms doc `ffeee7f1c37b43f12dfe349cc0df6e9ca599a31e`.
- Current branch head before this matrix update: `ffeee7f1c37b43f12dfe349cc0df6e9ca599a31e`. Exact-head CI must be checked on the final matrix commit; no local test execution is claimed.
- PR #27 remains draft/open/unmerged; `main` untouched. No paid services, credentials or live orders.


## Dec 18 — exact-head paper stop-risk regression correction

- Exact-head Full Python Regression on parent `0fec59448405d51a2dafc22b07c67af55bed9158` failed two newly added assertions (1,860 passed): expected INR 8.00 rather than the ledger's fee-inclusive INR 8.20 aggregate, and expected INR 2.00 rather than fee-inclusive INR 2.10 after a stop update.
- Root cause was fixture expectation, not a weakened risk gate: paper BUY fees are capitalized into average cost. The stop-risk helper correctly calculates from persisted average cost, so default 0.1% entry fee changes the cost basis from 100.00 to 100.10.
- Corrected the regression expectations/comments and documented the fee-inclusive basis.
- Commits: tests `a5bc4a2af62ee24ae0ff9f3139203e0f6ea07152`; risk contract `1b8990eae9b9c9b06094c57f546cb9204bfa733d`.
- **Current exact head:** `1b8990eae9b9c9b06094c57f546cb9204bfa733d`. New push/PR CI must complete before this correction is marked verified. No local test execution is claimed.
- Scope remains long-only paper stop-risk using fee-inclusive average cost. Exit fees/taxes, gaps, slippage, FX, borrow, margin, shorts and options remain excluded. Live brokerage remains disabled.
- PR #27 remains draft/open/unmerged; `main` untouched; no provider keys, paid services or live orders.


## Dec 18 follow-up — Market Data licensing assertion consistency

- Investigated exact-head Full Python Regression failure on workflow run [#50184577779](https://github.com/unknown-100105/FinAI/actions/runs/50184577779): 1,859 passed and one failed because the test still expected the stale label `Internal use`, while the provider catalogue correctly states `Personal non-professional use only`.
- The branch's current API regression now explicitly asserts the personal/non-professional scope and rejects the stale label; added an explicit negative assertion to prevent recurrence.
- Corrected provider documentation that still described the plan generically as internal-use licensing.
- Commits: documentation `cb7cecf091ae1af77de7a3bd9c4517f787f7e531`; regression `d6eda71e0afbfe9b541eb98c7da26b933865dcc4`.
- Exact-head Actions are triggered by the new commits. This tranche is committed but **not yet CI-verified**; the earlier failure is evidence for the parent SHA only. No local tests or Windows runtime tests are claimed.
- This is a licensing-description/test consistency repair only. Provider keys remain unconfigured; no market data is fetched or redistributed.


## Dec 18 — chronological evaluation harness

- Added `trading_intelligence/evaluation.py`: evaluator-driven expanding-window validation, fold-level metric validation/summary, and a separate explicit final-holdout evaluation call.
- Added `tests/test_chronological_evaluation.py` for train/validation boundaries, embargo, aggregate metrics, null metrics, holdout isolation and invalid metric output.
- Commits: evaluator `e1a0f47efe5c3045f9984124d6d4e5630db6005f`; tests `138f38acb40f623768ed573f5e7152a6c12724e2`; trading documentation `bb5aab95f882e4591c46df667d524ef95cc9fac6`.
- Status: implemented and regression tests committed; exact-head GitHub Actions verification is pending. No local test execution or Windows runtime verification is claimed.
- Boundary: generic evaluator callback only. It is not yet wired to the OHLC backtest engine's warm-up/order/position lifecycle, does not automatically purge overlapping labels, and does not establish point-in-time survivorship/corporate-action correctness or trading edge. Final holdout must be inspected only after strategy choices are frozen.


## Dec 18 — chronological evaluation CI regression repair

- Exact-head CI on parent `5d177d030b8e04d5cf862f27b271bfc8dd0bdcac` exposed two stale regression expectations in the new walk-forward tranche (Core Validation and Full Python Regression): the holdout boundary test used an exactly-sufficient 20-observation split while expecting rejection; the second expanding fold expected one extra training observation beyond the configured validation+embargo progression.
- Corrected only the fixtures: insufficient holdout now uses 19 observations; second fold training ends at index 52 and validation begins at 54 for min_train=40, validation=10, embargo=2. Split implementation was unchanged.
- Commits: `6a34f30fc63f5e59e5224ab39e9fed23d0d0cda4` and `41d9b5111ccd3602c23c63545ea26c8eb326d21e`.
- On parent SHA, frontend build, Windows launcher parse, RAG keyless, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills passed; backend-keyless and Full Python Regression failed on the two test assertions (1,869 passed / 2 failed in full suite). The parent failure is not a current-head result.
- Exact-head push workflow lookup for `41d9b5111ccd3602c23c63545ea26c8eb326d21e` currently shows Full Python Regression queued; PR-event lookup is empty. **Fix is committed; exact-head CI remains pending and must not be marked green.** No local test execution claimed.
- PR #27 remains draft/open/unmerged; `main` untouched. Live brokerage disabled; no paid resources, provider keys or live orders.

## Dec 18 — forward-label purge implementation (CI pending)

- Added caller-controlled `purge_bars` to expanding-window research evaluation. The effective gap is `embargo + purge_bars`; the response records both and the combined excluded interval.
- Final-holdout evaluation removes the trailing research observations that could carry labels overlapping the holdout. The holdout suffix itself is unchanged and the removed range is returned explicitly.
- Added regressions for fold boundaries, final holdout isolation, negative values and boolean coercion.
- Commits: implementation `4fb67478c5b16d3d2764e3520cf3897fc7866958`; tests `069b1245ac20a3d3be7f8efb9c5e49b86619e5e6`; trading docs `e4629d3a25fa43d1b510790a7c0a2e858bf1a20d`.
- This remains a caller-supplied horizon safeguard, not automatic label introspection or a cure for upstream leakage. OHLC order/position lifecycle integration and point-in-time universe/corporate-action controls remain outstanding.
- Exact-head CI for the final documentation head must complete before this tranche is marked verified. No local tests are claimed.

## Dec 18 — auditable walk-forward exclusion ranges (CI pending)

- Each expanding-window fold now returns the exact half-open excluded interval `[train_end, validation_start)` and repeats the configured embargo and label-purge counts on the fold record.
- Added a regression asserting `[30, 35)` for a two-bar embargo plus three-bar purge.
- Commits: evaluator `d1357a2a73627e53db4da98201a1e04367b22c0a`; regression `8f9d4e45e4252fdbf96f476e11c3c1220af8f21b`; trading docs `229797c2671c188b9e533f8fa64d599f08d3460b`.
- This is an auditability improvement only. The caller still supplies the correct forward-label horizon; no automatic label inspection, OHLC lifecycle integration, or point-in-time universe/corporate-action control is implied.
- Exact-head CI must pass before this tranche is marked verified. No local test execution is claimed.
- PR remains draft/open/unmerged; `main` untouched.


## Dec 18 — evaluator mutation isolation

- Walk-forward fold evaluators and the separately invoked final-holdout evaluator now receive deep-copied observation slices. Mutating a callback's records cannot modify the caller's dataset or contaminate later fold inputs.
- Added regressions for source preservation and cross-fold isolation; contract and deep-copy cost/compatibility are documented in `docs/CHRONOLOGICAL_EVALUATION_CONTRACT.md`.
- This prevents callback mutation as one contamination path; it does not prevent a callback from reading external/global full-dataset state or fix feature/label leakage. Exact-head CI is required before marking verified.


## Dec 18 follow-up — Trading Intelligence numeric input integrity

- Added a shared request-model pre-validator for Trading Intelligence APIs: JSON booleans are rejected wherever the declared financial field is a float/finite-float, rather than being coerced to 0/1. Explicit boolean controls remain supported.
- Added API regression cases for boolean initial capital, risk percent, maximum position percent, transaction fees and slippage on the backtest route.
- Files: `app/trading_intelligence_api.py`, `tests/test_trading_intelligence_backtest.py`, `docs/TRADING_INTELLIGENCE.md`.
- Implemented and test code committed; exact-head CI and Windows runtime remain to be verified. No local test execution is claimed.
- This closes a JSON type-coercion path only. It does not expand the backtest's asset coverage or establish realistic market data, profitability, broker execution or production readiness.


## Dec 18 — direct backtest OHLCV boolean rejection

- Hardened `trading_intelligence.backtest.run_backtest` itself to reject boolean open/high/low/close/volume values before numeric conversion. The HTTP `Candle` schema already rejects booleans; this closes the separate direct-library/research-caller path.
- Added parameterized direct-engine regressions for all five OHLCV fields in `tests/test_trading_intelligence_backtest.py`.
- Commits: implementation b478a63991e8dfd63f9dc4a7993e4e8cd2cf658e; tests 6549f61256b3c56704116a7235bde2551315511d; contract note 9f41f88da9baedf10cea4ee30e0ee5d681b1e133.
- Exact-head CI is required before this tranche is marked verified. No local repository test execution is claimed.
- Scope boundary: no authenticated source, exchange sequence, timestamp provenance, point-in-time universe or survivorship guarantee is added. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 18 — OHLC backtest entry-volume participation cap

- Added a configurable entry-bar volume participation ceiling to the deterministic OHLC backtest. Default: 10%; accepted range: greater than 0% through 100%.
- Quantity is now constrained by stop-risk budget, equity-notional cap, and the entry candle's reported volume participation. Zero-volume entry candles cannot fill.
- Trade records expose entry-bar volume and realized participation percentage; assumptions explicitly state that order-book depth, partial fills, queue position, intrabar volume curves and market impact are not modeled.
- Regression coverage: low-volume quantity ceiling, zero-volume no-entry and invalid participation bounds.
- API field is inherited by walk-forward requests; no provider or live execution integration is implied.
- **Verification:** implementation and tests committed; exact-head GitHub Actions must complete before marking this tranche verified. No local test execution or Windows runtime testing is claimed.


## Dec 18 — direct backtest sizing boolean guard

- `run_backtest()` rejects boolean values for all six numeric sizing/cost settings before Python float coercion; HTTP schema validation remains a separate boundary.
- Added direct-engine parameterized regression coverage for capital, risk, notional cap, fees, slippage and volume participation.
- Code commit: `1cf44df6814728d85664d440d6c0a0c0b0fc2d91`; test commit: `5fdefdcbda820145a31041fd9b9ecd993b14ecb8`.
- Latest documentation/matrix commit records this tranche. Exact-head CI must complete before this is marked verified; no local test run is claimed.
- This closes a Python type-coercion path only; no new feed, broker, execution or strategy validation is implied.


### Dec 18 — direct backtest payload boundary validation

- Hardened the direct Python backtest entry point against malformed/non-mapping payloads, non-text instrument/strategy metadata, malformed bar containers and non-object candles.
- Converts numeric-setting and OHLCV integer overflow into stable ValueError validation failures.
- Regression additions: malformed payload/candle variants, identifier type coercion and huge integer inputs.
- Commits: implementation 6f3c70beb0be15d6ef75a91109588d128d36d7b6; tests e3f3022cd5d440e3b02233e1241620a7d780b9cd; trading docs 885fa6a5dbdaf3d1178fc59640edcd0c3614b57d.
- Status: committed; exact-head CI pending. No local test execution or Windows runtime test is claimed. This is input integrity only, not market-data authenticity, strategy validation or live trading.


## Dec 18 — future-dated backtest input gate

- The direct Python backtest engine rejects candle datasets whose latest timestamp is in the future relative to server UTC; the guard is not limited to HTTP/Pydantic callers.
- Added direct-engine regression coverage with a future-dated final candle.
- Commits: implementation 110c01b1a2c5aad3a3684cca4b2352c9d5b7a134; regression 6b0de30a1d4f5bbf031b1d3e61f719be8ac0f642; Trading Intelligence documentation d119c92c2ed55d164d961b8753cf2ad1c649c907.
- Exact latest matrix commit is recorded by this update. CI must complete on the final matrix SHA before this tranche is marked verified; no local test run is claimed.
- Limitation: timestamps remain user-supplied and unauthenticated; server-clock comparison cannot prove vendor/exchange origin, publication time, clock synchronization, corporate-action adjustment or point-in-time universe membership.
- PR #27 remains draft/open/unmerged; `main` untouched. No live feeds, broker orders, provider credentials or paid services.


## Dec 19 — walk-forward direct-call validation tranche

| Area | Implemented | Regression added | Integrated | Exact-head CI | Remaining boundary |
|---|---|---|---|---|---|
| Walk-forward request/domain input validation | Yes — mapping, candle sequence, boolean/overflow/non-finite/out-of-range capital rejected | Yes — malformed direct-call payloads, containers and capital | Existing walk-forward API and research engine reused; no route change | Pending at documentation time for head `facd36599300b7da2140d531d6374771aae9a9f7` | No local execution claimed; data provenance, survivorship, venue costs and performance validation remain outstanding |

Commit sequence: `3f48b471eb30a3b3d98bf75b24fe7e376cb7f7d6` (domain validation), `de0f6e3af91f728aec3c7e35f7cbc0b13a245fa8` (regressions), `facd36599300b7da2140d531d6374771aae9a9f7` (documentation). This is input-boundary hardening, not a claim that walk-forward results are validated trading performance.


## Dec 19 — walk-forward test collection fix

| Area | Implemented | Regression | Exact-head CI | Boundary |
|---|---|---|---|---|
| Huge-integer invalid-capital fixture collection | Explicit pytest parameter ID prevents pytest from stringifying a 10,001-digit integer | Original `10**10000` input and rejection assertion are preserved | Pending for `94c0b4479838e68755e06cc346a2222fd5e68f2c` | Test harness collection fix only; does not change production validation |

Parent `40fba1f401fb30f3fe3dfdc69ee5a4446eab4ff7` Full Python Regression failed during collection in `pytest_generate_tests` because pytest attempted `str(10**10000)` while generating a parameter ID. Exact failure: Python's 4,300-digit integer conversion guard. The production `run_walk_forward` code was not implicated. No local test execution is claimed. PR remains draft/open/unmerged; `main` untouched.


## Dec 19 — paper risk-limit configuration boundary

- Hardened `paper_trading.risk_limits._resolve_limit` for both environment configuration and direct helper callers: only text is accepted; raw length, significant digits, exponent and adjusted magnitude are bounded before quantization; non-finite, negative, over-limit and sub-paisa values fail with `ValueError`.
- Decimal quantization and limit formatting use a private precision context. Unset/blank values retain defaults and literal zero remains the documented explicit disable switch.
- Added direct-call regression coverage for booleans, numeric/container values, extreme exponents, overlong strings, upper bound, minimum cent and formatting.
- Files: `paper_trading/risk_limits.py`, `tests/test_paper_risk_limits.py`, `docs/PAPER_LEDGER_NUMERIC_INPUT_BOUNDS.md`.
- Commits: implementation `43facb2ee162a24ad49b874f407f6131b72a3a17`; tests `08583887d8815fbfa9a4f77403b60722954aabb3`; documentation `93309bec1e9b7af6ca920455c0dd131c7d438f18`.
- This is configuration/input hardening, not a new portfolio risk model. Zero still explicitly disables that particular paper limit. No local tests or Windows runtime tests are claimed; exact-head CI must pass before verification.


## Dec 19 — reject boolean coercion across finance, portfolio and paper APIs

- Added a shared Pydantic request base for the primary finance, budgeting, portfolio, stress-test and paper-trading request models in `app/main.py`. JSON booleans are rejected when the field is a float/FiniteFloat or Decimal financial value; explicit boolean control fields remain accepted.
- This closes the same `true`/ `false` → 1/0 coercion class already guarded in the Trading Intelligence request models, and applies to nested request models such as portfolio assets and budget expenses.
- Regression coverage in `tests/test_finance_api_validation.py` checks EMI, SIP, compound-interest, nested portfolio numeric inputs and paper-order quantity, plus a positive test for explicit boolean controls.
- Commits: API `aaf177bea3e50ea785056a455bda941ab0335bec`; tests `2e624deef60468ec70742e3645280fcbbb40155d`, `6e5fd74b04ec9db9a0459eb668acdd9d998f74cf`.
- Exact-head CI is pending until GitHub Actions reports results for the final documentation commit. No local test execution or Windows runtime verification is claimed.
- This is request-schema integrity hardening only. It does not alter calculation formulas, verify user-supplied portfolio values, authenticate prices, or enable brokerage execution.


## Dec 19 follow-up — nested numeric collection validation

- Extended the shared finance request validator to recursively reject booleans inside lists, tuples, sets and dictionaries whenever the target field is typed as float/FiniteFloat or Decimal. This closes coercion paths in portfolio return arrays, stress-shock maps and nested budget-expense objects, not only top-level scalar fields.
- Added API regressions for boolean values nested in `periodic_returns`, `sector_shocks` and `monthly_expenses`.
- Commits: recursive validator [5827e8c](https://github.com/unknown-100105/FinAI/commit/5827e8c76221706a8dd85b582455bd74f55c89cf); tests [8dbf31f](https://github.com/unknown-100105/FinAI/commit/8dbf31f8260facae8e48f586029cd76b9a6f2934).
- Exact-head CI remains pending for the documentation head. No local test execution is claimed.

## Dec 19 — suitability comparison confidence parity

- **Implemented:** multi-candidate `/suitability/compare` now applies the same optional caller-confidence floor as single-candidate `/suitability/evaluate`; missing or below-floor scores abstain and cannot appear in ranked candidates.
- **Regression coverage added:** mixed candidate set (one eligible, two abstentions) and all-candidates-abstain case.
- **Safety semantics:** score remains caller-supplied and uncalibrated; default floor zero preserves prior behavior. A research candidate is not order authorization.
- **Verification:** code, tests and docs are committed; exact-head Actions status must be checked for the final head before calling this tranche CI-verified. No local execution or Windows runtime testing is claimed.


## Dec 19 — single-clock suitability evidence consistency

- **Implementation:** `/suitability/evaluate` now captures one server UTC instant and uses it for both the market-observation gate and the event-context freshness diagnostic.
- **Why:** previously the gate and the response diagnostic each called the clock separately. At a freshness boundary, the decision and the displayed age/freshness could disagree by the time elapsed between those calls.
- **Regression:** a deterministic advancing-clock test asserts exactly one clock read and identical market/event evidence ages at the inclusive boundary.
- **Safety:** timestamps remain caller-supplied and unauthenticated; the change makes the response internally consistent but does not verify a feed, authorize an order, or change paper/live execution policy.
- **Verification:** committed; exact-head GitHub Actions must pass before this tranche is marked verified. No local test run or Windows runtime check is claimed.


## Dec 19 — event-context suitability diagnostics tranche

- Added explicit abstention reason codes for required event context that is unavailable, missing a timestamp, stale, or future-dated.
- Corrected the `fresh` diagnostic so a recent timestamp cannot be reported as fresh when the caller explicitly marks the event context unavailable.
- Added API regressions for all four conditions and documented that metadata freshness does not authenticate news coverage or provider provenance.
- Code commit: `13b42f26d555b6e72b3d176edb26d42ee595f764`; test commit: `b7b1ff47a84ec8408962c88a583f3553468ecc92`; API docs: `86b910d418d1577588c9df1afa09803fd45f1ae2`.
- Exact current head after this matrix update is recorded by the commit returned below; exact-head CI must pass before this tranche is marked verified. No local execution is claimed.
- Status: **implemented + regression tests committed; integration is within the existing suitability API; CI pending; provider-authenticated event/news feeds remain external**. Research/paper only; no order authorization.


## Dec 19 — event-context CI fixture repair

- GitHub Actions on parent head `a9e1066128bd8c670dbe77eaa5645f688c9bb6ec` exposed one regression-fixture defect in `tests/test_strategy_suitability_api.py`: the new stale-event test read `max_event_context_age_seconds` from a shared payload that did not set the optional field. Both backend-keyless and full Python regression failed at the same test with `KeyError`; the remaining 1,429 backend-keyless tests and 1,981 full-suite tests passed.
- Fixed the fixture by setting the explicit 60-second event-context freshness threshold in the shared payload. No production gate or validation behavior was weakened.
- Test fix commit: `c94d9ee4ccf9be8b6901d4edf2a862a517c974ec`.
- **Status:** fixture repair committed; exact-head Core Validation and Full Python Regression are pending. Do not treat the parent failure as a production-code failure, but do not claim the repair verified until exact-head workflows pass. No local execution or Windows runtime verification is claimed.
- Event timestamps remain caller-supplied/unauthenticated; freshness does not establish news coverage, feed provenance or order authorization. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 19 — event-context request-contract regression correction

- Exact-head CI on `b8c6edc57d34e534f0e1688d98e8aa62b68895c7` found the event-context regression test represented an unavailable timestamp as `event_context_available=true` with a null timestamp. The request model correctly rejected that contradictory payload with HTTP 422 before the suitability domain gate ran.
- Updated the API regression fixture to represent missing feed data as `event_context_available=false`, with no timestamp, and assert the fail-closed `EVENT_CONTEXT_UNAVAILABLE` reason. Stale and future-dated available observations continue to exercise the domain gate.
- Test commit: `3e388a8ea82cfdff9b0575667eb062ed12b5fcbf`.
- Exact-head CI is pending for this correction. The parent SHA's backend-keyless and full Python jobs each had one failing assertion in this test (1,429 and 1,981 passing tests respectively); frontend build, Windows launcher parse, RAG/keyless, knowledge substrate, research schema, concept bottleneck and agent skills checks passed.
- This corrects test semantics only; the request validation contract remains strict. Caller-provided event timestamps are not authenticated, and no news provider, live feed or order authorization is implied. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 19 — atomic suitability-gated paper BUY integration

- Added `POST /api/v1/paper-trading/orders/suitability-gated` with required suitability evidence and an idempotency key; the existing manual paper-order endpoint remains backward-compatible.
- The shared suitability primitive is evaluated under the ledger's SQLite `BEGIN IMMEDIATE` transaction before any cash/position/order mutation. The same transaction then enforces existing pause, notional, concentration, cash and stop-risk checks. `NO_TRADE` rolls back without a fill.
- The idempotency fingerprint includes canonical suitability evidence; changed evidence under the same client order ID conflicts. The response includes the deterministic gate reasons and explicitly labels the evidence caller-supplied/unauthenticated.
- Added API regressions for accepted fill/replay, cost-overwhelmed abstention with unchanged ledger state, kill-switch rejection and non-BUY rejection.
- Code commits: `ad4cd2475a53a8bf52d97733872edfb0aa7d181f` and ordering correction `f623ebb3950f1064972aec6241bdaadeaff0155e`. **Exact-head CI is pending; do not mark this tranche verified until workflows pass.** No local test run is claimed.
- Boundary: manual paper orders remain available without strategy evidence; this is not an authenticated feed pipeline, not broker authorization, and not live execution. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 20 — walk-forward fold dispersion tranche

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward return consistency diagnostics | Population standard deviation and max–min range of fold net-return percentages added to summary | Deterministic regression asserts range and non-negative dispersion | Existing `/api/v1/trading-intelligence/walk-forward` response and research UI data path; no new endpoint | Pending on latest documentation/matrix head | Descriptive cross-fold dispersion only; not annualized volatility, Sharpe, confidence interval, calibrated uncertainty or future-performance evidence |

Commits: engine `748799642934f8b6a8567bb56d05133f49705da1`; tests `86d722dcb084f6e359c3a2c8807993d34928eb1b`; contract docs `ff0bd459318b855c11af14b6c6ccf5175f26a456`. No local test execution is claimed. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 20 — robust fold-return dispersion diagnostic

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward fold-return dispersion | Added median absolute deviation (MAD) beside population standard deviation and range | Deterministic assertion recomputes MAD from returned fold returns | Existing walk-forward API summary; no new endpoint or dependency | Pending for this new head | Descriptive statistic over 2–5 folds only; not calibrated uncertainty, annualized risk or future-performance evidence |

The MAD is the median absolute distance from the median fold return and reduces sensitivity to one extreme fold relative to standard deviation. See TRADING_INTELLIGENCE.md. No local test run is claimed.


## Dec 20 — exact-head CI evidence for robust fold-return dispersion

Exact tested branch head before this evidence-only update: `ad0d4127c7f591f41a0525dd926cb16e8aad1b4d`.

- Push Core Validation: **success**.
- Push Full Python Regression: **success**.
- Push Knowledge Substrate Research: **success**.
- Pull-request Core Validation: **success**.
- Pull-request Full Python Regression: **success**.
- Pull-request Knowledge Substrate Research: **success**.
- Pull-request Research Schema Checks: **success**.
- Pull-request Concept Bottleneck Research: **success**.
- Pull-request Agent Skills Validation: **success**.

This verifies the implementation and regression suite at the exact SHA above under the repository's current CI workflows. It does not constitute local execution on the user's Windows machine, live-feed validation, hosted inference availability, brokerage integration, or production-readiness evidence. The documentation update itself creates a new head and must receive its own exact-head CI before that new head is marked verified. PR #27 remains draft/open/unmerged; `main` is untouched.


## Dec 20 — even-fold MAD regression coverage

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward fold dispersion | Reuses the fold median for median return and MAD calculation | Added a four-fold even-sample regression that recomputes midpoint median and MAD; existing three-fold odd-sample test retained | Existing walk-forward API summary and response contract | Pending for latest head | Descriptive dispersion only; no calibrated uncertainty or future-performance claim |

Code: `6aaf780fc129a25010c8ff3485fd730a49970e6b`. Test: `87af2d5d6a9b8d8ff93588a73ea4c6e13b83318b`. Documentation: `21f85252f4a1b35319deac442c9a279e602d439c`. No local test execution is claimed.


## Dec 20 — walk-forward downside fold-return RMS

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward downside dispersion | Added root mean square of negative per-fold net-return percentages; positive folds contribute zero | Added negative-trend regression that independently recomputes the summary value from returned fold returns | Existing walk-forward API summary; no new endpoint or dependency | Pending on this new head | Descriptive 2–5-fold statistic only; not annualized downside deviation, expected shortfall, calibrated uncertainty or future-performance evidence |

Code and regression are in `trading_intelligence/walk_forward.py` and `tests/test_trading_intelligence_walk_forward.py`. No local test execution is claimed. PR #27 remains draft/open/unmerged; `main` untouched.


## Dec 20 — walk-forward negative-fold frequency

| Area | Implemented | Regression | Integrated | Exact-head CI | Boundary |
|---|---|---|---|---|---|
| Walk-forward negative-fold frequency | Added negative fold count and percentage from per-fold net returns | Summary regression independently recomputes both values from returned fold rows | Existing walk-forward response summary | Pending on latest head | Descriptive frequency over 2–5 configured folds; not a calibrated loss probability or forecast |

Code: `trading_intelligence/walk_forward.py`; regression: `tests/test_trading_intelligence_walk_forward.py`; contract: `docs/TRADING_INTELLIGENCE.md`. No local execution is claimed.
