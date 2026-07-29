# Facet Gate Threat Model

## Scope And Assets

The facet gate protects maintainer attention and the precondition for reviewing code
that will execute through Controller delegatecall with custody authority. It also handles
Claude OAuth access, GitHub tokens, RPC provider credentials, Actions capacity, model
quota, and the integrity of the canonical PR status.

The gate is not final security approval. A green gate is followed by human review.

## Trust Boundaries

- The protected base workflow, rulebook, review methodology, checks, and approved specs
  are trusted policy inputs.
- Facet implementation branches, diffs, tests, docs, commit messages, PR bodies,
  comments, changed instructions, and local skill output are untrusted.
- A same-repository writer is authorized to submit branches and trigger automatic model
  spend, but their PR code is still hostile input to custody review.
- GitHub-hosted runners, pinned third-party action commits, Anthropic, and RPC providers
  remain external dependencies.
- Fork PRs are unsupported for facets and fail closed because required secrets and
  judgment review are unavailable.

## Data And Execution Flow

1. A protected-base `pull_request_target` workflow creates a pending custom check on the
   PR head, then `detect` classifies the merge-base-to-head diff without secrets.
2. Facet diffs run the protected base version of deterministic checks against PR code.
   Foundry coverage executes PR-controlled Solidity/configuration with RPC credentials.
3. The seeded-defect self-test proves the protected mechanical gate still catches its
   fixtures.
4. Only after both jobs pass does Claude receive its OAuth credential. Claude runs from
   the exact protected base checkout. PR blobs are materialized as inert indexed text;
   approved specs come from the merge-base. Tool hooks and post-run validation restrict
   reads to approved workspace paths, and the tool set excludes Bash, file writes, web
   access, subagents, and test execution.
5. A deterministic validator checks the closed JSON contract, rule IDs, rulebook-derived
   severities, text bounds, tool-use trace, initialization model, and actual model usage.
   Workflow checkout provenance binds the validated report to the event head, base, and
   merge-base.
6. The status coordinator composes one SHA-bound comment and completes the custom
   `Facet Gate / Gate status` check on the PR head. It does not ask Claude to paraphrase
   mechanical findings.

## Threats And Controls

### Self-Modified Enforcement

A facet could modify `checks/`, fixtures, exceptions, or standards to approve itself.
Facet jobs restore `checks/` from the event base before execution. G-2 independently
rejects gate-policy paths in a facet diff. Gate-maintenance PRs run their proposed
seeded-defect suite but cannot simultaneously be valid facet submissions.

### Prompt Injection And False Evidence

PR content can contain reviewer instructions, fabricated test claims, misleading names,
or generated PR prose. PR paths are renamed to inert indexed snapshots so nested
agent-memory filenames are not loaded as instructions; G-4 also mechanically rejects
agent memory/configuration files. The reviewer never reads the PR body as evidence. The
local authoring skill and PR template state that CI re-derives all results.

### Credential Theft Through Untrusted Execution

Claude cannot invoke Bash or Foundry, and its job does not receive RPC values. This
prevents PR tests from running inside the Claude OAuth credential boundary. Read hooks
exclude `.git`, process/system paths, workflow configuration, and gate scripts; execution
metadata is revalidated before any model-authored text is published.

The deterministic coverage job still exposes RPC URLs to PR-controlled Foundry code.
Foundry configuration, cheatcodes, network requests, or future tool behavior can disclose
or consume those credentials. Same-repository branch access does not sandbox code. The
operator accepted this risk to preserve automatic fork coverage; dedicated revocable
provider credentials and external rate limits limit impact but do not prevent theft.

The ordinary `.github/workflows/ci.yml` test and coverage jobs have the same broader RPC
exposure and remain part of this accepted repository-level risk.

### Missing Or Stale Approval

Skipped jobs previously appeared compatible with branch protection and old PASS comments
could survive failed runs. The protected workflow creates one pending custom check on the
PR head and completes it only after exact-provenance artifacts and comment delivery are
validated. Missing detection, deterministic evidence, self-tests, AI output, model proof,
or review execution produces failure. The updater rechecks current head/base SHAs before
mutating the paginated bot comment.

The completed status is also bound to the event base SHA. Branch protection must require
the PR branch to be up to date before merge; otherwise a later base-policy change does not
automatically trigger a new `pull_request_target` run.

The custom check is a communication surface, not an authenticity boundary: contributor
workflows use the same GitHub Actions App and can create a same-named context. Merge
enforcement must use a ruleset-required workflow bound to the protected owner workflow,
or a dedicated GitHub App unavailable to contributors.

### Model Variation

The action commit is pinned and `claude-fable-5` is explicitly requested. The provider
may initialize or bill an automatic fallback or resolved model identifier. The validator
requires non-empty initialization and usage metadata with positive output usage, and the
canonical status displays requested, initialized, and observed identifiers. Variation
therefore cannot occur silently, but it is accepted rather than treated as a gate failure.

### Action Supply Chain And GitHub Permissions

Third-party actions in the gate are pinned to full commits. The workflow definition comes
from the protected base, so a PR cannot replace its required check. Job permissions are
scoped: ordinary jobs receive contents-read, initialization/status jobs alone receive
checks-write, and only the status job receives pull-request write. Claude is explicitly
given the workflow's read-only GitHub token, avoiding the action's broader OIDC GitHub App
exchange.

### Cost Abuse

Automatic triggers allow every mechanically clean same-repository facet SHA to start a
paid review. Per-PR concurrency cancels overlapping stale work, and deterministic-first
ordering avoids spending on obvious failures. Turn and time limits bound one run.

They do not bound distinct sequential pushes, reopen cycles after a new SHA, or many PRs.
The selected automatic trigger policy therefore permits a writer or compromised account
to consume model quota. Provider account limits bound financial exposure but create a
denial of service when exhausted. This is accepted and unresolved. A protected per-SHA
maintainer authorization or an external queue with an atomic repository budget is needed
to remove it.

### Queue And Concurrency Denial Of Service

Per-PR concurrency avoids cross-PR queue starvation but permits parallel spend. A single
repository-wide Actions concurrency group would cap parallelism while allowing an
attacker to starve or replace legitimate queued work; it would not cap sequential spend.
The current design therefore does not present global concurrency as a budget control.

### Comment Spoofing

PR authors can post the marker text. The updater only reuses a marker comment authored by
`github-actions[bot]`, searches all comment pages, and binds displayed status to the exact
head SHA and run. Branch protection relies on the check result, not comment text.

## Failure Policy

- Mechanical finding: FAIL; Claude does not run.
- Gate self-test failure: FAIL; Claude does not run.
- Fork facet PR: FAIL at adversarial-review stage.
- Claude unavailable, timed out, canceled, or malformed: FAIL.
- Valid review under an automatic fallback or resolved model: continue and report model
  variation.
- Confirmed judgment violation at any severity: FAIL.
- Clean automated result: PASS for the exact SHA; human review remains required.
- No non-shared facet source diff: PASS as not applicable; an existing facet comment is
  updated to remove stale status.

## Residual Risks

- Accepted RPC credential disclosure/consumption by same-repository PR code.
- Accepted unbounded aggregate automatic Claude triggering, constrained only externally.
- Accepted review-quality variation when Anthropic uses a fallback or resolved model.
- GitHub/Anthropic/provider outages block valid facets.
- Deterministic regex checks are incomplete proofs; Claude and humans remain required.
- A compromised protected base, maintainer account, or pinned action dependency is
  outside the PR-level control boundary.
