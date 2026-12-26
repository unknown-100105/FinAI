# Risk allocator stop-price response regression

**Implemented:** 2026-12-15  
**Branch:** `work/finai-completion-research`

## Defect

The allocator validated each candidate's entry and stop prices and used both to compute stop distance, but its normalized internal candidate record retained only the entry price. The response serializer subsequently read the missing normalized `stop` field while building each allocation. A valid allocation therefore raised a `KeyError` at response construction instead of returning the sized result.

## Fix

The normalization record now retains the already validated stop price alongside the entry price. The response can therefore echo the exact stop used for sizing. No sizing formula, stop validation rule, or execution behavior changed.

## Regression test

A focused test allocates a valid LONG candidate and asserts:
- the allocation remains a paper-sizing candidate;
- the entry price is echoed;
- the stop price is echoed exactly.

## Verification boundary

The branch's prior exact-head Core Validation and Full Python Regression runs failed in their backend test steps; this defect is a concrete response-construction failure found during that investigation. The fix has been committed with a focused regression test. The new exact-head Actions results must complete before the fix is marked CI-verified. No local Windows test or live execution is claimed.
