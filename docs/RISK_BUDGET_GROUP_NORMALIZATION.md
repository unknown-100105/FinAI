# Exposure-group balance normalization guard

The risk allocator and the API's open-position snapshot reconciliation now use
one shared canonicalizer, `normalize_exposure_group`. It collapses repeated,
leading and trailing whitespace, applies Unicode case folding, and returns an
uppercase canonical key. The API aggregates equivalent open-position labels
before comparing caller-supplied balances or passing them to the allocator.

For example, `Technology Services`, ` technology   services `, and
`TECHNOLOGY SERVICES` represent one exposure bucket. Unicode case-fold
equivalents such as `Straße` and `STRASSE` also share a key.

The allocator rejects duplicate normalized keys in an existing-balance map
instead of silently overwriting either amount. This is important because
discarding one balance could understate existing concentration and permit an
oversized candidate. The API separately aggregates the classified open-position
snapshot and reconciles any caller-supplied balance against that aggregate.

Regression coverage:
- `tests/test_risk_budget_group_normalization.py`: canonicalization and
  duplicate-key rejection at allocator level.
- `tests/test_risk_budget_new_exposure_group_api.py`: equivalent labels across
  multiple open positions aggregate into one API-level exposure bucket.

This remains a data-integrity guard, not authenticated sector/issuer
classification. Callers still provide labels and balances; the service does
not verify them against a security master or broker. It does not provide
correlation, beta, delta-adjusted or venue-margin controls. Exact-head CI must
pass before this tranche is considered verified.
