# Dec 8 — unknown strategy candidates fail closed visibly

The strategy suitability engine previously skipped a candidate whenever its `style` was not in `SUPPORTED_STYLES`. That made the scanner's output incomplete: an unsupported or misspelled strategy disappeared instead of explaining why it could not be evaluated.

## Change

- Every candidate is retained in `ranked_candidates`, including unknown styles.
- Unknown styles receive `STRATEGY_STYLE_UNSUPPORTED`, score with zero regime-fit contribution, and status `NO_TRADE`.
- They cannot become the selected candidate.
- Candidate numeric validation remains strict, and the engine still reports `CANDIDATE_FOR_REVIEW` rather than authorizing an order.
- Added a regression proving a misspelled/unknown style is present, explicitly rejected, and cannot produce a candidate selection.

## Safety boundary

This does not automatically add an unknown strategy to the supported catalogue. A new strategy still requires explicit implementation, prerequisites, costs/risk treatment and tests. This change only makes unsupported input observable rather than silently dropping it.

## Verification

Implementation commit: `f6585f6aa931dcbd764d91b76248c34b8116ab06`  
Regression commit: `e669e7962c2acb223b39284d280aad71dcd29fe2`

Exact-head CI is required before marking this change CI-verified. No local test execution is claimed. Derivative `contract_metadata_valid` remains an upstream assertion, not authenticated exchange-master verification.
