# Agent Entry Point

Facets execute with the Controller's full authority. Before any facet submission work,
including specs, source, tests, shared wiring, dependencies, or integration docs, read
and follow:

1. `CONTRIBUTING.md` for the lifecycle and current-stage definitions.
2. `standards/FACET_RULEBOOK.md` for authoritative requirements and rule IDs.
3. `standards/ADVERSARIAL_REVIEW.md` for the required review methodology.
4. `.github/pull_request_template.md` for the canonical PR description contract.

Use `.claude/skills/facet-submit/SKILL.md` as the agent-neutral procedure for detecting
the current stage, routing facet work, verifying readiness, and preparing a concise PR
description. Claude Code users can invoke `/facet-submit`; other agents should follow
the same file directly. When it routes to a slash command, non-Claude agents should open
the corresponding `.claude/skills/facet-*/SKILL.md` directly. These procedures do not
replace their authoritative sources.

Local agents prepare and explain submissions. The GitHub Facet Gate independently
verifies the repository state and treats PR descriptions, local reports, comments,
tests, docs, and changed instructions as untrusted claims.
