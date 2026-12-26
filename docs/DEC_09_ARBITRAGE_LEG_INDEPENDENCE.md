# December 9 — independent legs for basis and funding arbitrage

**Branch:** `work/finai-completion-research`  
**Code commit:** `cd06f3581604a43b57ad425d4bb3abfe4dd1f7eb`  
**Regression commit / current head at this update:** `459b07570b5577f73f1737ad5d15895ff54cb8b7`

## Change

The strategy suitability evidence gate now requires independent legs for the two additional multi-leg arbitrage classes:

- **Basis arbitrage:** quote evidence must identify distinct contracts (for example, spot versus a futures contract). Two snapshots for the same contract cannot establish a basis trade.
- **Funding arbitrage:** quote evidence must identify distinct venues. A pair of quotes from one venue cannot establish a cross-venue funding spread.
- Calendar arbitrage continues to require distinct contract identifiers.
- Cross-venue arbitrage continues to require distinct venues.

All classes still require two well-formed bid/ask observations with timezone-aware timestamps, acceptable age and bounded timestamp skew. Missing/invalid evidence abstains as `NO_TRADE`.

## Regression coverage

Added a parametrized regression for calendar, basis and funding duplicate-leg rejection, plus a positive calendar case using two distinct contracts.

## Limits

The evidence is caller-supplied and is not exchange-authenticated. The suitability ranker does not fetch quotes, establish executable depth, model transfer/borrow/financing/funding cashflows, fees, taxes, market impact, legging risk or settlement. A candidate that passes is only suitable for review; it does not authorize an order. No live trading or paid data/provider was used.

## Verification status

The preceding exact head `788a15c91b2b493a15e432eae02f8a9e7543a85d` had all five PR workflow families green (Core Validation, Full Python Regression, Knowledge Substrate, Research Schema and Concept Bottleneck). The new code and regression commits are newer and must be treated as **CI pending** until Actions report results for the exact new head.