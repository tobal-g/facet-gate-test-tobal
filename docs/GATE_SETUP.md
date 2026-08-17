# Advisory Review Automation

Claude review is a teammate workflow, not a facet gate. It posts findings, questions,
and suggestions while maintainers retain every policy and merge decision. Normal build,
test, repository coverage, and human-review requirements remain independent.

## Repository Setup

1. Configure `CLAUDE_CODE_OAUTH_TOKEN` as a repository or organization Actions secret
   with access to this repository. Rotate it under the normal secret-management policy.
2. Give Claude only the permissions each job needs. Automatic and authorized `@claude`
   runs may write pull-request comments directly; feedback learning keeps a separate
   fixed `github-script` publisher for comments, branches, and guidance pull requests.
3. Do not add the Claude review job to required branch-protection checks. Remove legacy
   `Facet Gate` statuses from branch protection while keeping ordinary CI checks.
4. Enable automatic review only for trusted repository branches. Fork submissions and
   comment-triggered runs must not execute pull-request-controlled code with base
   repository credentials.
5. Support maintainer `@claude` interactions on pull-request issue comments, review
   comments, and replies. Run them from a protected default-branch checkout and let
   Claude post each response as a normal new top-level comment. Load that checkout's
   `CLAUDE.md`, `REVIEW.md`, and standards guidance rather than instructions supplied by
   the PR.

The non-blocking `review-context` job checks out the exact base SHA separately from the
synthetic PR merge, runs only the trusted base version of `checks/review_context.py`, and
uploads observations for the reviewed head. Foundry is installed before collection so
`cast` is available to recompute ERC-7201 slots. The job has no Claude or RPC secret and
never executes a PR-supplied script. Automatic review waits for this job but continues
if context generation or artifact download is unavailable. Context observations are
untrusted review data, not findings or verdicts.

There is a one-time rollout limitation for the pull request that first introduces the
collector: its base commit may not contain `checks/review_context.py`, so the trusted
base copy cannot run and automatic review proceeds without context. After that pull
request merges, normal later pull requests use the collector from their base commit.
Never execute the pull-request-authored collector as a fallback.

The automatic job is limited to non-draft branches in this repository. It follows the
previous trust model: the repository root contains protected base-branch guidance (the
pinned Claude action may restore protected files from the current base branch), the
synthetic merge is isolated under `pr-merge/` with recursive dependencies, and Claude
receives the review RPC variables. Foundry is installed, and Claude may run the narrow
allowed Forge command families against `--root pr-merge` when useful. Tests are
available, not mandatory. Fork and comment-triggered Claude jobs keep protected
checkouts, receive no permission to execute PR code, and do not run tests.

## Review Behavior

The workflow should follow `REVIEW.md` and
`standards/ADVERSARIAL_REVIEW.md`:

- classify points as findings, questions, or suggestions;
- support concrete claims with code paths and evidence;
- treat deterministic warnings as context, not conclusions;
- avoid duplicate comments and overall verdicts;
- write direct, concise, factual Plain English focused on behavior, impact, and evidence;
- use the soft, complexity-proportionate writing budgets in `REVIEW.md` without dropping
  material points or enforcing a technical length limit;
- read the full conversation before responding;
- retract or narrow a point when code evidence changes the conclusion; and
- treat ordinary authorized maintainer replies as feedback without requiring special
  learning syntax.

If the repository requires all conversations to be resolved, automatic findings should
use a top-level summary with file and line links rather than bot-created inline threads
that could indirectly block merge.

## Guidance Learning

Automatic and conversational Claude runs may post only their top-level pull-request
comments; they do not modify repository content. A reusable lesson from maintainer
discussion may trigger a separate, narrowly permissioned path that:

1. verifies the discussion and current code;
2. creates or updates a dedicated guidance branch;
3. proposes a focused change only to `REVIEW.md`; and
4. opens a normal pull request for maintainer review.

Never write learned guidance directly to the default branch. Do not convert one-off
exceptions into general policy without evidence that the reasoning is reusable.
Standards changes are ordinary human-authored pull requests and are outside automated
learning output.

## Operational Checks

After workflow changes are reviewed:

- confirm Claude's check is not required by branch protection;
- confirm normal build, test, and coverage checks remain required;
- inspect job permissions separately for automatic review, `@claude` interaction, and
  guidance proposals;
- test automatic review and ordinary maintainer replies on a same-repository branch;
- test that an untrusted fork cannot access secrets or execute privileged code;
- test that an updated head may receive a new review, while a run with no new useful
  information avoids posting or posts only a brief status when needed;
- test that every direct `@claude` trigger receives a normal new response rather than
  editing an earlier comment;
- test that unavailable review context does not prevent automatic review;
- test a supported maintainer counterargument and confirm Claude acknowledges the
  changed conclusion; and
- test that reusable learning opens a reviewable guidance PR rather than writing to the
  default branch.

GitHub authentication, branch protection, workflow permissions, and event behavior must
be verified in the repository settings and Actions service; local documentation checks
cannot prove them.
