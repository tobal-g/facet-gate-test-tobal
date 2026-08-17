---
name: facet-preflight
description: Collect ordinary build, test, documentation, and advisory review evidence before opening or updating a PAU facet PR. Use when a facet is believed ready for maintainer review.
---

# Facet Preflight

Prepare concise evidence for reviewers. Preflight is a local readiness aid, not a merge
gate, and its output is not proof that the facet is safe.

## Procedure

1. Read the current design spec, facet, interface, wiring, integration document, and
   relevant threat-model changes for drift.
2. Run `forge build --sizes ./src`.
3. Run the narrowest affected tests first, then `FOUNDRY_PROFILE=ci forge test` when the
   required RPC environment is available.
4. Inspect coverage for unexercised authority and value paths. Do not treat a percentage
   alone as a security conclusion.
5. Run `/facet-audit` and resolve concrete defects. Keep open policy questions visible
   for maintainers rather than inventing an answer.
6. Inspect `git diff --check`, the final diff, and repository status. Do not modify or
   remove unrelated worktree changes.

## Output

Add a concise verification section to the PR:

```text
## Verification

- `forge build --sizes ./src`: <result>
- targeted tests: <commands and results>
- `FOUNDRY_PROFILE=ci forge test`: <result or reason not run>
- coverage reviewed: <relevant gaps or result>
- facet audit: <finding/question/suggestion counts and link or summary>
- spec and docs checked against final code: <yes or remaining follow-up>
```

Report numbers and limitations. Do not announce an overall result, paste obsolete gate
reports, or imply that this evidence replaces maintainer review.
