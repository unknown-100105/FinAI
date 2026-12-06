# Exposure-group balance normalization guard

The standalone risk allocator normalizes exposure-group identifiers by trimming
whitespace and converting them to uppercase. Existing balances are now built
incrementally and duplicate normalized keys are rejected.

For example, `Tech` and ` tech ` in the same request are ambiguous: accepting
both and silently retaining only one value could understate existing exposure
and allow an oversized candidate. The allocator therefore rejects the complete
request before sizing any candidate.

This is a data-integrity guard, not authenticated sector/issuer classification.
Callers still provide group labels and existing balances; the service does not
infer or verify them against a security master or broker. It does not provide
correlation, beta, delta-adjusted or venue margin controls.

Regression coverage: `tests/test_risk_budget_group_normalization.py`.
