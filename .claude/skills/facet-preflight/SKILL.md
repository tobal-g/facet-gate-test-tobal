---
name: facet-preflight
description: Final local validation before opening a facet PR — runs deterministic checks, gate self-tests, build, tests, coverage, and an independent adversarial audit for an exact base and HEAD. Use when a facet is believed complete.
---

# Facet Preflight

CI's `Facet Gate` is a hard required check; a PR that fails it wastes a round-trip.
Preflight applies the same requirements locally and assembles the evidence the PR
template asks for. CI independently re-runs mechanical checks and a nondeterministic
Claude review, so a green local preflight does not guarantee a green CI result.

## Procedure

Resolve the exact intended PR base and merge-base, record HEAD, and require a clean
worktree before producing final evidence. Require the target base tip to equal the
merge-base so local checks match protected CI policy. Run each step; stop on first failure:

1. **Deterministic gate** — `./checks/run_all.sh --base <exact-merge-base>`
   (full run including coverage; needs `MAINNET_RPC_URL` etc. exported for fork tests).
2. **Gate self-test** — `./checks/fixtures/test_gate.sh`
   (derive the passed/failed count from output; do not hardcode the fixture count).
3. **Build & full test suite** —
   `forge build --sizes ./src && FOUNDRY_PROFILE=ci forge test`
   (the existing CI workflow runs this too; a facet PR must not break anything).
4. **Adversarial audit** — `/facet-audit`, until confirmed-violations is empty.
5. **Docs freshness** — re-read `docs/<NAME>_INTEGRATION.md` against the final code:
   keys, signatures, events, refill matrix (doc drift was the most-repeated PR #204
   finding class).

## Output

Return only this compact evidence block to `/facet-submit`, which places it below the
template's existing `Preflight report` heading:

```
- HEAD: <sha>
- target base tip: <sha>
- merge-base: <sha>
- checks/run_all.sh: PASS (base: <merge-base sha>)
- gate self-test: <n>/<n>
- forge build --sizes: PASS
- forge test (ci profile): <n> passed, 0 failed
- coverage src/facets/<dir>/: 100.0% lines, 100.0% branches
- /facet-audit: 0 confirmed violations, <n> notes (summarized in review context)
- spec: specs/<dir>.md @ <merged commit>
```

Repeat the coverage and spec-provenance lines once for every touched facet.

Numbers, not adjectives. The CI reviewer treats the report as claims and re-derives
everything (X-6). Put concise audit notes or validation limitations in the template's
`Review context`; do not paste the full audit transcript into the PR body.
