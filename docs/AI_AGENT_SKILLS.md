# FinAI Agent Skills Library

**Status:** Initial project skill set added to the FinAI completion branch on December 10, 2026.

## Purpose

FinAI maintains a repository-local library of task-specific instructions for AI coding agents. The files follow the portable Agent Skills structure: one directory per skill, a required SKILL.md entrypoint, and YAML frontmatter containing a unique name and a description that explains when to use it. Skill bodies contain the workflow and domain guardrails. This is an instruction layer; it does not retrain a model, install tools, grant permissions, configure API keys or implement the underlying software capability.

Canonical location:

    .github/skills/<skill-name>/SKILL.md

The current six skills are intentionally narrow:

| Skill | Primary responsibility |
|---|---|
| quantitative-research | Research hypotheses, strategy/instrument evidence, econometrics, baselines and multiple-testing control |
| backtesting-risk | Time-aware simulation, execution costs, portfolio risk, paper controls and fail-closed controls |
| financial-ai-ml | Model/engine selection, deterministic-first architecture, evaluation, RAG and provider safety |
| market-data-engineering | Data adapters, provenance, timestamps, freshness, instrument metadata and synchronized quotes |
| production-engineering | Existing language stack, APIs, persistence, security, Windows reliability and integration |
| github-workflow | Repository changes, PR constraints, exact-head Actions verification and truthful status reporting |

Use the smallest relevant skill set for each task. For example, a market-feed adapter change should normally use market-data-engineering and production-engineering; a strategy experiment should use quantitative-research and backtesting-risk. Avoid loading all six for an unrelated task.

## Discovery and compatibility

The Agent Skills format is an open, folder-based convention. GitHub Copilot in VS Code recognizes project skills under .github/skills. VS Code documents Codex workspace discovery through its experimental Codex integration; native Codex CLI discovery conventionally uses .agents/skills. This repository keeps .github/skills as its canonical source to support the project's GitHub/Copilot workflow and avoid maintaining duplicate skill copies. A Codex setup that does not enable workspace discovery may need a local configured skill path or a deliberate copy/sync step.

Skills are not guaranteed to be automatically activated by every AI product. Check that the active coding agent supports project skills and that repository/workspace customizations are enabled. The skill content can still be opened and supplied manually to an agent that does not discover it automatically.

## How to use

1. Open the FinAI repository as the workspace in a skill-compatible coding agent.
2. Ask for a task that clearly matches one or two skill descriptions, or explicitly mention the skill name (for example, "Use the backtesting-risk and quantitative-research skills").
3. Confirm the agent inspected the existing implementation and documentation before proposing parallel architecture.
4. Require tests and exact-head CI evidence for code changes. A skill instruction is not a substitute for running tests.
5. Review the result and update the relevant skill only when a real recurring failure or new invariant has been identified.

## Validation

Run locally from the repository root:

    python scripts/validate_agent_skills.py

The standard-library-only validator checks that every skill has valid frontmatter, a lowercase hyphenated name matching its directory, a non-empty description and body, unique names, and no more than 500 lines. GitHub Actions runs the same check when the skill library or validator changes.

The validator is a focused structural check. It does not prove that the agent platform loaded a skill, that instructions are followed, or that application tests passed.

## Authoring rules

- Keep the frontmatter name identical to the parent directory and use lowercase letters, digits and hyphens.
- Make the description specific about both the work performed and the situations that should trigger the skill.
- Keep each skill focused on one coherent discipline. Prefer concise procedures and checklists over generic persona language.
- Add supporting references only when the skill needs detailed material; keep the main SKILL.md concise and progressively load extra references.
- Make all claims evidence-based. Distinguish documented requirements, implemented code, automated tests, integration and external verification.
- Never weaken safety, privacy, financial risk or project-owner constraints. Skills may guide a workflow but must not authorize a live trade, paid service, secret, destructive repository action or PR merge.
- Do not add a model-specific prompt that would make the skill unusable with other compatible agents.

## Scope and limitations

The initial library documents project practices; it does not add new market feeds, trading strategies, model integrations, test evidence, production infrastructure or execution capabilities. Those require separate implementation and verification. In particular, live brokerage execution remains disabled, provider credentials and paid resources are not assumed, and user-side Windows runtime testing remains an external verification step.
