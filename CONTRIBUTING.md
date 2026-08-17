# Contributing A Facet

Facet contributions are reviewed as security-critical Controller code. Maintainers own
protocol policy and merge decisions; automated review provides advisory evidence.

## Workflow

1. **Agree on the integration.** For new work, start from `specs/TEMPLATE.md` and open a
   focused `specs/<dir>.md` proposal. Capture authority, assets, chains, rate-limit
   keys, receivers, protocol trust, configuration, and recovery behavior.
2. **Implement from the agreed design.** Study the closest existing facet and the
   guidance in `standards/FACET_RULEBOOK.md`. Keep the change focused, but include
   shared test or documentation updates that are genuinely needed.
3. **Test the security boundary.** Build and run the affected unit, integration, and
   fork tests. Exercise authorization, unconfigured and exact-limit behavior,
   receivers, balances, approvals, slippage, protocol edge cases, and recovery.
4. **Review before opening the PR.** Use `standards/ADVERSARIAL_REVIEW.md` or
   `/facet-audit` to trace every authority and value path. Resolve concrete defects;
   surface policy uncertainty as questions for maintainers.
5. **Open the PR against `dev`.** Summarize the design and evidence, link the spec or
   relevant discussion, identify protocol assumptions, and list exact test commands.

Spec-first and integration documentation are strong defaults for new facets, not
retroactive merge conditions. Maintainers may accept a contextual exception or a
separate follow-up when timing, existing work, or protocol scope warrants it.

## Useful Skills

| Skill | Purpose |
|---|---|
| `/facet-spec` | Draft and review an integration design |
| `/facet-scaffold` | Create a small starting structure from the design |
| `/facet-audit` | Perform an advisory adversarial self-review |
| `/facet-preflight` | Collect ordinary build, test, documentation, and review evidence |

## Expected Evidence

A complete contribution usually includes the facet and interface, dispatch wiring,
tests on each relevant chain, version coverage, integration documentation, and any
necessary threat-model or operational updates. The exact set follows the integration's
behavior rather than a fixed file checklist.

Run at least:

```bash
forge build --sizes ./src
FOUNDRY_PROFILE=ci forge test
```

Fork tests need the corresponding RPC environment variables. If part of the suite
cannot run locally, state the limitation and the narrower tests that did run.

## Review Discussion

Explain disagreements in ordinary PR replies and include code or deployment evidence.
No special format or phrase is required. Reviewers should reconsider points when the
evidence supports the reply, while maintainers make the final policy decision.

Reusable lessons can be proposed as a separate, focused guidance pull request. They are
never written directly to the default branch from an ordinary review conversation.
