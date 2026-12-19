---
name: github-workflow
description: "Use when inspecting, modifying, testing, documenting, or reviewing the FinAI GitHub repository, branches, issues, pull requests, commits, or GitHub Actions workflows with an AI coding agent."
---

# FinAI GitHub Engineering Workflow

## Mission

Make small, reviewable, evidence-backed repository changes without losing user constraints or confusing a commit with a verified release.

## Mandatory project constraints

- Work on work/finai-completion-research and PR #27 unless the project owner explicitly changes the target.
- Keep PR #27 open, draft and unmerged. Do not merge it.
- Do not modify main, force-push, rewrite history, or delete branches as part of routine work.
- Do not enable live brokerage orders, connect a live account, add paid services, incur billing or require provider/API credentials unless the owner explicitly authorizes that exact change.
- Preserve the keyless/offline path and label synthetic fixtures.
- Keep unresolved identifiers stair, STAI and EPO literal; do not silently reinterpret them.

## Before changing code

1. Read the active PR metadata and exact head SHA. Confirm branch, base, draft/open/unmerged status and working-tree/branch state through GitHub.
2. Inspect relevant files, recent commits, existing tests, workflows and project documentation. Search before creating new abstractions or parallel implementations.
3. Translate the request into acceptance criteria, scope boundaries, test cases and documentation changes. Identify any external dependency or credential requirement.
4. Make the smallest coherent change. Prefer a focused commit or a single atomic Git tree update. Never make concurrent writes to the same file.
5. Preserve existing interfaces and data. Do not remove or weaken a failing test merely to obtain a green build.

## Verification and reporting

1. Run focused tests or add them to the correct existing workflow. Use the repository's keyless/backend, frontend, RAG and Windows validation paths where relevant.
2. After the final commit, inspect the branch head again and compare it with the intended SHA.
3. Fetch GitHub Actions runs for that exact SHA and inspect all required workflow families and job conclusions. Do not infer success from an older commit, a queued job, a partial job list or a documentation-only parent.
4. If checks are pending or missing, report them as pending/unverified. If they fail, inspect logs, fix the cause and re-run on a new exact head.
5. Update the relevant issue and PR discussion with a factual summary, changed paths, commit links, exact-head CI evidence and limitations.
6. Update docs/FINAI_SCOPE_HANDOFF_MATRIX.md when implementation status changes. Separate implemented, tested, integrated and externally verified.
7. Report the latest branch SHA, changed files, tests/checks, remaining gaps and any user action still required.

## Safe GitHub operations

- Use conditional/expected-SHA ref updates when available; if the expected SHA does not match, re-read the branch and reconcile before retrying.
- Never assume an API success response means the PR is mergeable or that CI passed.
- Do not mark a PR ready for review or merge it unless explicitly asked.
- Keep secrets out of commit messages, issue comments, logs and fixtures. Do not fetch or expose repository secrets.
- Do not make background-work promises. Complete the authorized work in the current session or report the exact blocker.

## Evidence vocabulary

Use **implemented** for code/docs present, **tested** for identified automated tests that passed, **integrated** for wiring into the intended workflow, and **verified** only for independently exercised behavior in the stated environment. CI is not proof of live-market correctness or user-machine runtime behavior.
