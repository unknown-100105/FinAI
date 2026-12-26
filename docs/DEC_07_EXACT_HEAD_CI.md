# Dec 7 — exact-head CI verification

**Branch:** `work/finai-completion-research`  
**PR:** #27 (open, draft, unmerged)  
**Verified commit:** `d58171b86f7016f8460bc822419a1d71f306c292`

The paper risk preview CI repair removed an unreachable outer `except ValueError` from `app/main.py`. Both branch-local handlers remain, mapping allocator validation failures to HTTP 422. The repair did not alter sizing or risk policy.

## Exact-head GitHub Actions

All five applicable workflow families completed successfully for this exact SHA on both push and pull_request events:

| Workflow | Push run | PR run | Result |
|---|---:|---:|---|
| Core Validation | [47704940771](https://github.com/unknown-100105/FinAI/actions/runs/47704940771) | [47704947268](https://github.com/unknown-100105/FinAI/actions/runs/47704947268) | Passed |
| Full Python Regression | [47704940800](https://github.com/unknown-100105/FinAI/actions/runs/47704940800) | [47704947262](https://github.com/unknown-100105/FinAI/actions/runs/47704947262) | Passed |
| Knowledge Substrate Research | [47704940830](https://github.com/unknown-100105/FinAI/actions/runs/47704947246) | [47704947246](https://github.com/unknown-100105/FinAI/actions/runs/47704947246) | Passed |
| Research Schema Checks | — | [47704947256](https://github.com/unknown-100105/FinAI/actions/runs/47704947256) | Passed |
| Concept Bottleneck Research | — | [47704947305](https://github.com/unknown-100105/FinAI/actions/runs/47704947305) | Passed |

The combined commit-status endpoint returned no legacy status entries; the workflow-run records above are the evidence. This verifies repository CI at this commit, not Windows runtime behavior, live feeds, provider availability, market-data provenance, or brokerage execution.

## Remaining risk-preview boundary

The endpoint is a preview, not a capacity reservation or atomic order transaction. Candidate sector/issuer labels remain caller-supplied and unauthenticated; duplicate symbols/issuers are rejected in a batch. Existing holdings and later concurrent orders are not reserved by the preview. No live execution is enabled.
