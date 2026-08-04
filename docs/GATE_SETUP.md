# Facet Gate — Activation Guide (repo admins)

Everything in this repo's facet gate ships inert until two admin actions are taken.
Total effort: ~10 minutes. Until both are done, the gate runs but does not block.

## 1. Add the Claude and RPC credentials (2 min)

Settings → Secrets and variables → Actions. Add these as repository secrets, or confirm
that organization secrets with these names grant access to this repository:

- `CLAUDE_CODE_OAUTH_TOKEN` — a dedicated Claude Code OAuth token. Rotate it according
  to the repository's secret-management policy. The job caps itself at 50 turns.
- `MAINNET_RPC_URL`, `BASE_RPC_URL`, and `AVALANCHE_RPC_URL` — dedicated, revocable,
  low-quota RPC endpoints for review. The workflow exposes these values directly to
  Claude and to any allowed Forge test it runs; provider quotas, rotation, and access
  controls must therefore bound their impact.

The RPC values are also available to the deterministic job. Organization-level Actions
secrets are sufficient when the repository has access to them; a separate GitHub
Environment is not required.

## 2. Make the checks required (3 min)

Settings → Branches → branch protection rule for `dev` (and `master` if facet PRs can
ever target it) → **Require status checks to pass** → add:

- `Facet Gate / Deterministic checks`
- `Facet Gate / Gate self-test (seeded defects)`
- `Facet Gate / Adversarial review`

Notes:
- Non-facet PRs: the deterministic job passes vacuously and the adversarial review is
  skipped (a skipped check satisfies branch protection). Maintainer PRs aren't slowed.
- Fork PRs never receive the repository secrets (the workflow uses the `pull_request`
  trigger), so the adversarial review cannot run on them and they cannot merge. External
  teams get a branch in this repository after spec approval.

## 3. Operating model (context, not action)

- The rulebook (`standards/FACET_RULEBOOK.md`) is owned by whoever maintains this repo.
  Every change to `standards/` or `checks/` must keep
  `./checks/fixtures/test_gate.sh` green — CI runs it on every PR, which forces rules,
  scripts, and seeded fixtures to evolve together (this is the anti-rot mechanism).
- No per-PR waivers exist by design. Pattern changes land as rulebook PRs first.
  Grandfathered deviations live in `checks/exceptions.json`, scoped rule+file, with
  rationale — extend it only via standards PRs.
- Humans review only green PRs. The gate's findings comment (posted on the PR) is the
  starting point; `notes` in the verdict are the unconfirmed suspicions worth a look.
- Open item at handoff: T-7's 100%-coverage bar was validated mechanically but not yet
  against a full fork run (local archive-RPC limits). The first facet PR — or a dry
  run of `python3 checks/check_coverage.py --base origin/dev~1` on a facet-touching
  commit in CI — confirms it. If the golden facet can't reach 100% branch, tune the
  bar via a standards PR (`--min-branch` flag in `checks/run_all.sh` + rulebook T-7).

## 4. Cost & noise controls

- The review job is path-gated (runs only when `src/facets/**` changes) and
  concurrency-capped per PR (new pushes cancel stale runs).
- `--max-turns 50` bounds each review; the structured-output schema prevents
  free-form verdicts.
- Claude has the existing read-only `Read`, `Grep`, and `Glob` tools plus narrow,
  read-only Git command families. Its only executable-code permissions are
  `Bash(forge build:*)`, `Bash(forge test:*)`, `Bash(forge coverage:*)`, and
  `Bash(forge inspect:*)`; arbitrary Bash is not allowed.
- `show_full_output` is disabled, and the workflow uploads no Claude transcript.
- If a review job flakes (API outage), re-run the single job from the Checks tab.

## 5. Local review and comment preview

Run the deterministic checks and seeded-defect self-test independently; both are fully
reproducible and use the same commands as CI:

```bash
./checks/run_all.sh --base <exact-base>
./checks/fixtures/test_gate.sh
python3 -m unittest checks/test_facet_gate_comment.py
```

An authenticated local Claude CLI can perform a read-only preview of an exact base/head
pair with the review prompt and structured-output schema embedded in the workflow:

```bash
python3 checks/run_adversarial_review.py \
  --base <exact-base> \
  --head <exact-head> \
  --output-dir .facet-gate-preview/<case>
```

The runner resolves both revisions to commit SHAs, reviews the head in a detached
temporary worktree, recursively initializes its dependencies, and writes `verdict.json`
and `comment.md`. It deliberately does not expose RPC credentials or execute Forge.
The verdict retains internal rule IDs, severities, files, optional lines, titles,
descriptions, notes, and the summary. The prospective public comment keeps the PASS/FAIL
heading and Unconfirmed notes, uses plain-English issue titles and descriptions, and does
not add internal rule/severity or automatic file/line labels; failed comments omit the
overall summary.

Inspect both files before pushing. The local Claude result is incomplete and predictive,
not authoritative: it reviews an exact head while GitHub authoritatively reviews its
synthetic merge, and model calls are nondeterministic.

## 6. Remote-only activation checks

After explicit approval, verify on a same-repository facet branch that the Claude action
can use each allowed Forge family, including fork tests through all three RPC endpoints,
while the job retains read-only checkout credentials, hidden full output, and no
transcript artifact. These properties cannot be proven locally without repository
secrets and the GitHub Actions service.
