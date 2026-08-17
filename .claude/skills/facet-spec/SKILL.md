---
name: facet-spec
description: Draft and review an integration design for a new PAU facet. Use when proposing a facet, resolving protocol or governance choices, or checking whether implementation has enough agreed context.
---

# Facet Spec

Use a spec to resolve expensive design questions before implementation. It records
maintainer intent and gives reviewers a comparison point, but code and deployed behavior
still require independent review.

## Procedure

1. Read `REVIEW.md`, `standards/FACET_RULEBOOK.md`, `docs/ARCHITECTURE.md`,
   `docs/THREAT_MODEL.md`, `docs/SECURITY.md`, and `docs/RATE_LIMITS.md`.
2. Copy `specs/TEMPLATE.md` to `specs/<dir>.md` and keep the frontmatter accurate.
3. Describe:
   - protocol contracts and deployment ownership;
   - each function, role, asset, chain, receiver, and state change;
   - every value or allowance path and its bounding rate-limit key and amount;
   - entry/exit and refill behavior, including deliberate asymmetry;
   - slippage, price, decimal, rounding, and mutable-registry assumptions;
   - standing approvals, opaque protocol data, asynchronous settlement, and recovery;
   - configuration order, partial-configuration behavior, monitoring, and failure modes;
   - dependencies and their pinned upstream source; and
   - tests needed to prove the important boundaries.
4. Compare the design with the closest facet, but explain protocol differences instead
   of copying its policy.
5. Mark unresolved deployment or governance choices as questions for maintainers. Do
   not disguise them as implementation details.
6. Prefer a focused spec PR before implementation. Maintainers may accept a different
   sequence for existing work, urgent audit scope, or an explicitly agreed follow-up.

## Review Checklist

- Can a compromised allocator select a target, receiver, spender, route, asset, or
  payload that the key does not identify?
- Is every outflow bounded by an enforcing limit or an explicitly described equivalent
  security model?
- Does the only exit remain available under registry changes, stale configuration, or
  exact safety boundaries?
- Which checks belong in the facet, and which are intentionally owned by governance or
  deployment tooling?
- Can an existing facet actually provide any proposed shared capability with its current
  interface and guards?
- Are protocol trust, operational assumptions, and accepted denial-of-service risks
  explicit enough for a reviewer to distinguish policy from a code defect?

If discussion changes the design, update the spec or link the accepted decision. No
special wording or prior guidance change is required for contextual exceptions.
