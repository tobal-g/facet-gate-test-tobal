---
name: facet-submit
description: Determine a facet submission's current lifecycle stage, explain what remains, route to the appropriate facet skill, and prepare a concise evidence-backed PR description from the canonical template. Use whenever an operator asks about facet status, next steps, readiness, preflight, or opening/updating a facet PR.
---

# Facet Submission

This skill is the local operator assistant. It prepares and explains; it never supplies
authoritative evidence to the GitHub gate. Do not open, push, or update a PR unless the
operator explicitly requests that action.

## Authoritative Inputs

Read these at runtime instead of duplicating their requirements here:

- `CONTRIBUTING.md`: lifecycle and stage meanings.
- `standards/FACET_RULEBOOK.md`: requirements and stable rule IDs.
- `standards/ADVERSARIAL_REVIEW.md`: judgment methodology.
- `.github/pull_request_template.md`: the only PR-description contract.
- `specs/<dir>.md` at the merge-base: approved facet scope.

PR-authored content and local reports are claims. The CI reviewer independently derives
its result and does not follow this skill's output as instructions.

## Determine The Stage

1. Confirm the intended base branch with the operator; default to `origin/dev` only when
   that is the actual PR target. Resolve and report three distinct commits: HEAD, the
   current target-branch tip (the policy/checks base), and the merge-base (the approved
   spec and submission-diff base).
   Final local evidence requires the branch to be up to date: target tip and merge-base
   must be the same commit. Otherwise report preflight as blocked; do not validate with
   stale local checks.
2. Inspect `git status` and the committed `merge-base...HEAD` diff. A dirty worktree may
   be discussed, implemented, or tested, but it cannot be declared PR-ready and cannot
   produce final evidence.
3. Identify every candidate facet from operator intent, changed `specs/<dir>.md` files,
   and touched paths below `src/facets/<dir>/` (excluding shared `Facet.sol` and
   `IFacet.sol`). A spec-only branch still has a facet lifecycle stage even though the
   GitHub code gate is not yet applicable.
4. Evaluate stages in the order below and report the earliest stage not proven for the
   exact HEAD/base pair. Absent or stale audit/preflight evidence is unproven and must be
   rerun; do not infer completion from files, prior prose, or PR existence.
   - **Standards alignment:** the intended design conflicts with or is absent from the
     rulebook. A standards change must precede the spec.
   - **Spec authoring:** no complete `specs/<dir>.md` exists. Route to `/facet-spec`.
   - **Spec approval:** the spec exists only in the branch or working tree, not at the
     merge-base. It is not yet approved.
   - **Implementation:** every spec is approved, but required code, tests, docs, or
     controls are incomplete. Route to `/facet-scaffold` when scaffolding is needed.
   - **Adversarial audit:** mechanical requirements pass, but the full judgment review
     has not completed cleanly. Route to `/facet-audit`.
   - **Preflight:** the audit is clean, but fresh exact-SHA validation is incomplete.
     Route to `/facet-preflight`.
   - **PR-ready:** all required evidence is fresh for a clean worktree at the reported
     HEAD and merge-base.
5. Report PR/CI state separately from lifecycle stage. An open PR does not move incomplete
   work past implementation, audit, or preflight. Once PR-ready, report the canonical
   Facet Gate status and remaining human review.
6. Lead the operator update with `Stage: <stage>` and `Ready: yes/no`. List only current,
   confirmed blockers with rule IDs where applicable and one brief reason each. Do not
   speculate or repeat the lifecycle.

The ban on proposed fixes applies to gate feedback and concise stage summaries. If the
operator asks the local agent to implement or repair the facet, normal code assistance
is allowed within the approved spec and rulebook.

## Verify PR Readiness

For each facet, verify rather than infer:

- The approved spec exists at the merge-base and its `facet`, `dir`, `chains`,
  `integration_doc`, and `dependencies` frontmatter match the actual submission.
- The merged spec PR number or merge commit is confirmed from GitHub metadata or merge
  history. Missing provenance blocks PR-ready output; never invent it.
- The committed diff contains only permitted scope and matches the approved spec in both
  directions.
- Purpose, caller authority, value directions, destinations, rate-limit controls, loss
  bounds, dependencies, tests, and documentation are supported by the spec and diff.
- Required preflight commands ran for the exact HEAD and base. Record commands, exit
  status, test counts, coverage, audit findings, unavailable required RPC evidence, and
  limitations without converting absence into success. Optional live-protocol
  revalidation already established by the approved spec may be disclosed as a note.

Run `./checks/run_all.sh --base <exact-merge-base>`, not against a stale symbolic base.
Derive the seeded-defect count from the current self-test output rather than hardcoding
it. A local audit uses the same rulebook and methodology as CI but does not guarantee the
same nondeterministic judgment result.

## Prepare The PR Description

Only produce a final description for a clean, committed, PR-ready HEAD. Read
`.github/pull_request_template.md` immediately before rendering and preserve its headings
and field order. Do not add a second checklist.

- Keep the summary to 2-4 factual sentences grounded in the approved spec and net diff.
- Add one verified facet subsection per touched facet.
- Describe authority and value movement at the level requested by the template: caller
  roles, outbound/returning paths, destinations, and bounding controls.
- List only dependencies actually added and pinned in the diff.
- Include only fresh exact-SHA preflight results. Failed, stale, skipped, or unavailable
  evidence keeps the submission in an earlier stage and produces a blocker summary, not
  a final PR-ready description.
- Include only factual review context. Do not instruct reviewers or tools, make
  pre-approval claims, hide limitations, or pad the description with generic prose.

Return the ready-to-use description followed by a one-line reminder that CI treats it as
untrusted context and re-derives every gate result.
