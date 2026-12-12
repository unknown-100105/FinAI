# Dec 7 CI repair — paper risk preview exception handling

The sector-aware paper risk preview introduced a dangling outer `except ValueError`
after both branches had already handled allocator validation locally. Python could
not parse `app/main.py`, so API test modules failed during collection before any
endpoint assertions ran.

The repair removes only that unreachable, syntactically invalid handler. The two
branch-local handlers remain and continue translating allocator `ValueError`
exceptions into HTTP 422 responses.

This is a syntax/collection repair, not a change to sizing, risk limits, sector
classification, or paper-order behavior. Exact-head CI must pass before this
repair is considered verified. Live brokerage remains disabled.
