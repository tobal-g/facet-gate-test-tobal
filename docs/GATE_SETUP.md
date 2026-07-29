# Facet Gate Activation Guide

The gate is enforceable only after credentials and branch protection are configured.
The workflow itself remains fail closed when Claude, model evidence, deterministic
evidence, or comment delivery is unavailable.

## 1. Configure Claude Review

Add `CLAUDE_CODE_OAUTH_TOKEN` under Settings -> Secrets and variables -> Actions. Use a
dedicated Claude Code OAuth credential with access to `claude-fable-5` or an
Anthropic-selected fallback model.

The workflow pins:

- `anthropics/claude-code-action` to commit
  `be7b93b1907a4abad570368f3c74b6fe3807510b` (`v1.0.183` at configuration time).
- `--model claude-fable-5` as the requested model.
- Read-only `Read`, `Grep`, and `Glob` tools. Claude cannot run PR code.
- A 35-turn limit and a 15-minute job timeout.

The validator checks both the initialization model and actual `modelUsage` in the action
execution record. Missing or malformed metadata fails the gate. An automatic fallback or
resolved model identifier is accepted when the action otherwise completes successfully;
the requested, initialized, and observed identifiers are recorded in logs and the
canonical status.
Fable requires a compatible account entitlement and may be unavailable under Anthropic
zero-data-retention mode, so prove the account configuration and any fallback behavior in
rehearsal logs.

## 2. Configure RPC Credentials

The deterministic facet-coverage job uses:

- `MAINNET_RPC_URL`
- `BASE_RPC_URL`
- `AVALANCHE_RPC_URL`

These values are exposed to Foundry processes controlled by same-repository PR code.
They can be disclosed or consumed by a malicious submission. The current operating
decision accepts that risk to preserve automatic fork coverage. Use dedicated,
revocable, tightly rate-limited provider credentials; never reuse credentials that grant
administrative or unrelated infrastructure access. Claude's credential-bearing job does
not receive RPC values and does not execute tests.

Fork facet PRs cannot receive the required credentials or Claude token and therefore
fail closed at the adversarial-review stage. The supported submission model remains a
same-repository branch granted after spec approval.

## 3. Require The Protected Workflow

For the `dev` ruleset, configure **Require workflows to pass before merging** and bind it
to the protected default-branch version of `.github/workflows/facet-gate-owner.yml`. Do
not rely only on a required status context: contributor workflows use the same GitHub
Actions App and can forge a same-named check.

The owner workflow exposes one user-facing custom status:

- `Facet Gate / Gate status`

Do not require the intermediate deterministic, self-test, detection, or adversarial job
names. The protected workflow creates `Gate status` as a custom check on the PR head; it
is the canonical aggregate for facet and non-facet PRs.
For facet PRs it passes only when mechanical checks, the seeded-defect self-test, strict
Claude output and execution-evidence validation, and the adversarial verdict all pass for
the current head SHA.

The workflow maintains one bot-authored `<!-- facet-gate-status -->` comment. Each push
replaces its content and binds it to the reviewed SHA and workflow run. A reverted facet
diff updates an existing comment to not applicable rather than leaving a stale PASS.

Enable the branch-protection option requiring branches to be up to date before merge.
Each result is bound to the event base SHA; without strict update enforcement, a later
`dev` policy/spec/code change does not by itself rerun `pull_request_target` for an
unchanged PR head.

Protect `.github/workflows/facet-gate-owner.yml`, `checks/`, and `standards/` with required
maintainer ownership/review and no contributor bypass. The protected workflow prevents a
PR from changing the running gate, but policy changes still become trusted after merge.

If the repository plan does not support required workflows, a dedicated GitHub App must
own the required check. A same-App branch-protection context is not a sufficient
authenticity boundary.

### Staged activation

1. Keep the current three legacy checks required while landing the new owner workflow,
   scripts, tests, docs, and skills. The new `pull_request_target` file must exist on the
   protected base before it can own a run.
2. On a follow-up non-facet PR, verify the protected owner workflow and custom head check,
   then enable the required-workflow ruleset and strict up-to-date enforcement.
3. Retire the legacy `pull_request` gate and remove its three required contexts only after
   the owner workflow is enforced. Never switch the required context before step 1 merges.

## 4. Operating Model

- A protected-base `pull_request_target` workflow runs on `opened`, `synchronize`, and
  `reopened` PR events targeting `dev`. PRs cannot replace the workflow that creates the
  required head check.
- Claude waits for deterministic checks and the gate self-test to pass. Mechanical
  failures are reported without starting a billable model session.
- Per-PR concurrency cancels stale in-progress runs. The final job treats canceled,
  skipped, missing, malformed, or stale required evidence as failure.
- Cancellation can leave an older custom check visibly pending; it remains merge-blocking
  and the superseding run creates the current check. Re-run the owner workflow if no
  superseding run exists.
- The protected base version of `checks/` evaluates facet PRs. A facet cannot modify the
  scripts that judge it. Changes to `checks/`, `standards/`, or the gate workflow run the
  proposed seeded-defect self-test as a gate-maintenance PR.
- All confirmed rulebook violations block, regardless of severity. Human review remains
  required after automated PASS.
- The PR body and local `/facet-submit` output are human-review context only. CI never
  treats either as proof or reviewer instructions.

## 5. Cost Boundary

The operator selected automatic Claude review for every mechanically clean,
same-repository facet head SHA. No maintainer label or dispatch is required.

Implemented waste controls are deterministic-first execution, per-PR cancellation,
path detection, exact current-SHA status, a turn limit, and a timeout. These do not cap
aggregate spend across many PRs or sequential clean pushes. A writer can consume Claude
quota and deny review capacity to other contributors. Configure account-level usage
limits and alerts as the hard external budget boundary.

This is an explicitly accepted unresolved risk, not a property enforced by the workflow.
Moving to per-SHA maintainer authorization or a budgeted external queue is required if an
aggregate repository spend cap becomes mandatory. See `docs/FACET_GATE_THREAT_MODEL.md`.

## 6. Rehearsal Evidence

Before enabling branch protection, capture runs proving:

- A mechanical failure blocks without invoking Claude and updates the canonical comment.
- A judgment-only violation blocks with concise non-prescriptive feedback.
- A clean current SHA passes and still states that human review is required.
- Empty/malformed output, action failure, and missing or malformed model evidence fail
  closed.
- FAIL-to-PASS pushes update the same comment ID without duplicates.
- Logs and status show the requested, initialized, and observed model identifiers,
  including any automatic fallback or provider-resolved identifier.
- Fork and non-facet behavior match the documented policy.
- Judgment seeds S90, S91, and S92 each produce their expected confirmed violations, and
  the clean judgment fixture produces none. Re-run these controlled paid checks after any
  model, prompt, action, methodology, tool-policy, or output-schema change.

To exercise judgment seeds through the authoritative CI reviewer, use the approved
rehearsal facet and one head SHA per scenario. Transpose only the semantic behavior from
S90, S91, or S92 into the facet/source test while keeping deterministic checks green;
record the expected R-3/R-5, R-2, or T-6/X-5 result before pushing. Restore the clean
facet for the zero-finding control. Files under `checks/fixtures/judgment/` are reference
seeds and do not trigger a paid review directly.

Record run IDs, head/base SHAs, expected versus actual outcomes, requested, initialized,
and observed model identifiers, runtime, cost, and residual risks in the rehearsal report.
