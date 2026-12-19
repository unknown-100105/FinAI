

## Dec 19 — exact-head CI recovery (05:57 IST)

The current PR branch head recovered from GitHub is `5b206ec32abd4ce10d69cfaacdc6c72174df7e07`. This is the signed-edge API regression handoff commit; its parent implementation/test commits are `34f6c6e`, `a81dc3b`, `dc5f51c` and `0ed10d2`.

All workflow runs returned for this exact SHA have now completed successfully:

**Push event**
- Core Validation [#50411684969](https://github.com/unknown-100105/FinAI/actions/runs/50411684969) — success.
- Full Python Regression [#50411684972](https://github.com/unknown-100105/FinAI/actions/runs/50411684972) — success.
- Knowledge Substrate Research [#50411684954](https://github.com/unknown-100105/FinAI/actions/runs/50411684954) — success.

**Pull-request event**
- Core Validation [#50411688051](https://github.com/unknown-100105/FinAI/actions/runs/50411688051) — success.
- Full Python Regression [#50411687869](https://github.com/unknown-100105/FinAI/actions/runs/50411687869) — success.
- Knowledge Substrate Research [#50411687996](https://github.com/unknown-100105/FinAI/actions/runs/50411687996) — success.
- Research Schema Checks [#50411687850](https://github.com/unknown-100105/FinAI/actions/runs/50411687850) — success.
- Concept Bottleneck Research [#50411688181](https://github.com/unknown-100105/FinAI/actions/runs/50411688181) — success.
- Agent Skills Validation [#50411687876](https://github.com/unknown-100105/FinAI/actions/runs/50411687876) — success.

This closes the previously queued CI status for the signed-edge tranche on this exact SHA. The combined commit-status endpoint returned no legacy status contexts; the workflow-run records above are the evidence. The next commit will require its own exact-head CI lookup.

The change fixes an important API/domain mismatch: negative finite gross edge is a valid signed estimate and must produce an explicit `NO_TRADE`, not a schema-level 422. The endpoint retains signed gross/net edge and reports cost-over-edge and below-minimum reasons. Boolean/non-finite values remain rejected; fees, slippage, risk and thresholds remain non-negative.

**Still not verified by this CI:** authenticated market feeds/news, atomic strategy-suitability-to-persisted-ledger BUY reservation, point-in-time survivorship/corporate-action integrity, venue-specific margin/borrow/funding/tax/settlement, complete strategy-wide holdout robustness, hosted inference capacity/provider failover, or Windows runtime on the user's machine. Live brokerage remains disabled; paper stops are metadata rather than broker orders. No local test execution is claimed.
