# Risk allocation response precision

The portfolio risk allocator keeps finite calculation values intact in its
response. It does not round units, notional, stop risk per unit, total stop
risk, stop execution reserve, or estimated initial margin to display precision.

This matters for small quote-currency instruments, fractional contract
multipliers and high-precision research fixtures: rounding a valid positive
quantity or risk amount to two/eight decimal places can make the returned
accounting disagree with the internal risk-budget consumption.

Clients should format values for display using the instrument's quote-currency
minor unit and venue precision metadata. Formatting must not be fed back into
risk calculations or used as an order quantity. The allocator remains a
paper-sizing candidate engine; it does not authenticate instrument metadata,
calculate exchange margin, or submit orders.

Regression: `tests/test_trading_risk_budget.py::test_allocation_response_preserves_sub_cent_notional_and_stop_risk_precision`.
