---
name: production-engineering
description: "Use when implementing or reviewing FinAI APIs, frontend workflows, persistence, security, configuration, Windows setup, observability, deployment, reliability, or application-wide integrations."
---

# Production Software Engineering

## Mission

Build maintainable, testable software that behaves safely when dependencies are absent or fail. Use the repository's established stack and prove each claim at the right evidence level.

## Repository technology strategy

- Python is the primary backend, finance, research, API and orchestration language. Follow existing FastAPI, Pydantic, pytest and Decimal-backed domain patterns.
- TypeScript and React are the frontend language/framework. Keep API types aligned with strict backend contracts and avoid putting financial authority in browser state.
- SQLite/SQL is used for local transactional persistence. Treat transaction boundaries, migrations, backup/restore and concurrent writes as correctness requirements.
- CSS owns presentation. Keep accessibility, responsive behavior, loading/error/empty states and visible data-quality states in mind.
- PowerShell scripts support the primary Windows 11 launch/test workflow. Preserve Windows paths, quoting, process lifecycle and clean shutdown behavior.
- YAML/JSON configure CI, workflows and typed fixtures. Validate schemas and avoid secrets.
- Do not add Rust, C++, Go, Java, WSL-only or Docker-only requirements by default. Introduce another language/runtime only for a specific requirement with measured evidence that the existing stack cannot meet it.

## Required workflow

1. Inspect repository structure, related implementation, architecture docs, current branch, recent commits and applicable tests before editing.
2. Define the smallest change that solves the requirement. Preserve public API compatibility unless a versioned breaking change is approved. Use strict input validation and explicit response schemas.
3. Put business invariants in domain/service layers and repeat critical authorization/risk checks at the trusted server boundary. Frontend validation is for usability only.
4. Make financial state changes transactional and idempotent. Ensure rejected operations do not partially mutate balances, positions, orders or configuration. Add concurrency tests for shared limits and account state.
5. Handle failure explicitly: dependency missing, provider timeout, malformed upstream data, stale data, database lock, disk full, invalid configuration and partial startup. Provide actionable errors without leaking credentials or sensitive state.
6. Follow secure defaults: least privilege, no hardcoded secrets, safe HTTPS validation, bounded request sizes, input/output validation, dependency review and redacted logs. Never commit tokens or real account data.
7. Preserve keyless/offline local operation. Optional providers must be disabled or clearly unavailable when unconfigured; the app must not fake market, account or inference data.
8. Add or update unit, API, integration and Windows-specific tests at the relevant layers. Keep test fixtures synthetic and explicitly labelled. Check frontend type/build and accessibility where UI changes.
9. Run focused tests first, then required regressions and exact-head CI. A workflow run for a previous SHA is not evidence for the current head.
10. Update docs and the scope/handoff matrix. State what is implemented, tested, integrated, externally verified and still blocked separately.

## API and persistence rules

- Use typed request/response models, explicit bounds, finite-number checks and stable error codes.
- Do not calculate risk, balances or P&L from UI-only or LLM-generated state.
- Use database transactions for coupled state; test rollback and process restart.
- Preserve audit-relevant timestamps, source provenance and decision reasons.
- Avoid adding infrastructure, services or packages without a clear benefit and a documented local fallback.

## Release language

Do not call the system production-ready because CI is green. State separately whether code exists, automated tests pass, components are integrated, and the target runtime/dependencies were independently verified. List remaining external blockers, especially provider credentials, real market data, deployment operations, security review and user-machine testing.
