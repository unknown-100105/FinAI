# Dec 15 CI repair — arbitrage edge assertion

The exact head `882d0985ce1ea39f9c34e763b846608b42f681f0` failed Core Validation and Full Python Regression on one stale exact-float assertion in `tests/test_order_book_depth.py::test_two_venue_depth_walk_uses_vwap_not_top_of_book`.

The implementation intentionally stopped rounding the raw arbitrage edge. The computed gross and net edge are mathematically equal in the zero-cost fixture, but the independent floating-point calculations differ by approximately 9e-14 bps. The old test required bit-for-bit equality even though the surrounding assertions already use pytest approximate comparisons for computed floats.

Repair: replace only that exact equality assertion with `pytest.approx`. No production calculation or decision threshold was weakened or changed.

- Repair commit: `b6ce9630854998a2792ded9127c43b6e12a57e11`.
- Exact-head CI for the repair commit: not yet returned at the time of this record.
- The prior failing head's Core Validation and Full Python Regression each failed only at this assertion; Knowledge Substrate passed. Frontend build, Windows launcher parse, and RAG keyless jobs also passed on that head.
- No local test execution or Windows runtime test is claimed.

This is a test expectation correction only. The order-book and cost assumptions remain caller-supplied and unauthenticated; no real feed or live execution is enabled.
