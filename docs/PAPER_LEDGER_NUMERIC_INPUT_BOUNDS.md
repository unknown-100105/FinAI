# Paper-ledger numeric input bounds

The SQLite paper ledger accepts numeric values from API callers and persisted simulation state. Its shared decimal parser rejects booleans and nulls, representations longer than 64 characters, more than 40 significant digits, exponents outside -40..30, and adjusted magnitudes outside -40..30 before downstream money/quantity quantization.

This is an input/resource-safety boundary, not a change to trading economics. It reduces the chance that hostile or accidental extreme Decimal strings cause expensive parsing or leak Decimal quantization exceptions from an order path. Ordinary financial quantities and prices remain supported.

Regression coverage: `tests/test_paper_ledger_decimal_bounds.py` covers null/boolean rejection, long strings, extreme positive/negative exponents, excess precision and a normal fractional order.

The ledger remains paper-only. Values are INR-assumed and simulated; this does not validate exchange tick/lot metadata, live quotes, margin, settlement, or broker execution.
