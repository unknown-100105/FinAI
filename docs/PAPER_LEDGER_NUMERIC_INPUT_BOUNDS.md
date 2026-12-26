# Paper-ledger numeric input bounds

The SQLite paper ledger accepts numeric values from API callers and persisted simulation state. Its shared decimal parser rejects booleans and nulls, representations longer than 64 characters, more than 40 significant digits, exponents outside -40..30, and adjusted magnitudes outside -40..30 before downstream money/quantity quantization.

This is an input/resource-safety boundary, not a change to trading economics. It reduces the chance that hostile or accidental extreme Decimal strings cause expensive parsing or leak Decimal quantization exceptions from an order path. Ordinary financial quantities and prices remain supported.

Regression coverage: `tests/test_paper_ledger_decimal_bounds.py` covers null/boolean rejection, long strings, extreme positive/negative exponents, excess precision and a normal fractional order.

The ledger remains paper-only. Values are INR-assumed and simulated; this does not validate exchange tick/lot metadata, live quotes, margin, settlement, or broker execution.


## Paper risk-limit environment parsing

The order-notional configuration parser applies the same fail-closed philosophy before the ledger is initialized. It accepts only text environment values (or `None` for the documented default), bounds raw length, significant digits, decimal exponent and adjusted magnitude, rejects non-finite/negative/over-limit values, and performs INR-paisa quantization in a private Decimal context. Zero remains the explicit opt-out; blank/unset remains the default.

Direct helper callers receive a stable `ValueError` for booleans, numbers and containers instead of incidental attribute/type exceptions. Extreme Decimal exponents and overlong values are rejected before quantization. Regression coverage is in `tests/test_paper_risk_limits.py`.

This protects startup/configuration handling only. Disabling a configured limit is still an explicit operator choice; the paper simulator remains non-brokerage software.
