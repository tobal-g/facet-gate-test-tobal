---
name: facet-audit
description: Perform an advisory adversarial self-review of a new or modified PAU facet. Use before opening or updating a facet PR, after significant implementation changes, or when reviewing facet security.
---

# Facet Audit

Review the facet as security-critical Controller code and produce evidence for the
author and maintainers. This skill does not issue an overall verdict or mechanically
enforce repository conventions.

## Procedure

1. Read `REVIEW.md`, `standards/FACET_RULEBOOK.md`, and
   `standards/ADVERSARIAL_REVIEW.md`.
2. Establish the relevant diff against `origin/dev` or the base supplied by the user.
   Read the facet, interface, wiring, tests, design spec, integration documentation,
   and affected security documents completely.
3. Follow the adversarial method:
   - enumerate Controller authority and every value or allowance path;
   - trace roles, delegated selectors, rate-limit keys, amounts, receivers, approvals,
     storage namespaces, and recovery paths;
   - compare design, code, deployment assumptions, and existing facet reachability;
   - cross-examine tests; and
   - re-read for composition with other facets and sibling Controllers.
4. Run targeted build or tests when they settle a factual question. State missing RPCs
   or other environment limits instead of inferring success.
5. Classify each point as a finding, question, or suggestion. A convention departure
   is not a finding without a concrete risk.
6. Read any existing maintainer replies. Verify them against current code and plainly
   retract or narrow an earlier conclusion when the evidence supports the reply.

## Output

```text
## Facet review: <Name>Facet @ <commit>

### Findings
- `<file>:<line>` <concrete path, effect, and evidence>

### Questions
- <protocol, deployment, governance, or accepted-risk context needed>

### Suggestions
- <test, documentation, convention, or maintainability improvement>

### Verification
- <commands and results>
- <environment limitations>

### Traces
- Authority: <entry point -> role -> reachable effect>
- Value exits: <path -> key/amount -> destination -> surviving exposure>
- Recovery: <exit behavior and failure direction>
```

Omit empty sections. Keep concrete custody findings prominent, but do not turn the
report into a merge decision. If a maintainer response establishes a reusable principle,
apply it now and suggest a separate reviewable guidance PR; never write it directly to
the default branch.
