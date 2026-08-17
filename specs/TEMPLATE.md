---
facet: <Name>Facet
dir: <kebab-dir>
chains: [mainnet]
integration_doc: <NAME>_INTEGRATION.md
dependencies: []
---

<!--
Copy to specs/<dir>.md. The frontmatter is a compact index that may be read by
advisory tooling, so keep these keys exact:
  facet            PascalCase contract name, e.g. ERC4626Facet
  dir              directory under src/facets/, e.g. erc4626
  chains           deployment or fork-test targets, e.g. [mainnet, base]
  integration_doc  filename under docs/ this facet documents itself in
  dependencies     lib/ submodule names this facet may add (empty list if none)

A focused spec PR is the preferred way to agree on a new integration before
implementation. Compare the implementation with the agreed design and explain
intentional differences, but treat the current code, protocol context, and maintainer
decisions as the review evidence. Frontmatter does not turn the prose into a mechanical
acceptance contract. See specs/README.md and .claude/skills/facet-spec for guidance.
-->

# <Name> Integration Spec

## Summary

<What this facet does, which external protocol it integrates, and why (the capital
allocation purpose). 2–4 sentences.>

## External protocol

- **Protocol:** <name, version>
- **Contracts touched:** <address + chain for each, with a one-line role>
- **Audited/battle-tested status:** <links>
- **Trust assumptions:** <what must be true of this protocol for funds to be safe —
  upgradability/admin powers, oracle usage, pausability, rebasing/fee-on-transfer
  behavior, donation/inflation surface>
- **Token and market compatibility:** <decimals, rebasing or fee-on-transfer behavior,
  oracle assumptions, stablecoin parity assumptions, and seeding requirements>

## Functions

Use one block per intended external function so reviewers can compare the design with
the implementation and discuss any differences.

### `<signature, e.g. deposit(address vault, uint256 amount, uint256 minSharesOut)>`

- **Role:** ALLOCATOR_ROLE | DEFAULT_ADMIN_ROLE
- **Value direction:** outbound (leaves custody) | returning (to proxy) | config
- **Rate limit:** <expected key identity and derivation, including parameters that can
  redirect value; enforcing decrease or existence check; amount accounted>
- **Refill:** `_tryIncreaseRateLimit(<opposite key>, <amount>)` | none, because <reason>
- **Loss bounds:** <minOut/maxIn params + admin caps (maxSlippage/maxExchangeRate)>
- **External calls:** <target.function via doCall/doCallWithValue; receiver is proxy>
- **Zero-amount semantics:** <allowed/forbidden, matching the protocol's documented
  behavior — cite it>

## Fund-exit map

Enumerate every path value can leave custody through this facet, each with its
expected bound. This table is preferred evidence for tracing custody and allocator
authority during review.

| # | Path | Destination | Bounded by |
|---|------|-------------|------------|
| 1 | <doCall deposit> | <vault, proxy receives shares> | <LIMIT_..., per (asset, vault)> |

## Storage & constructor

- **ERC-7201 storage fields:** <admin parameters only, or "none">
- **Immutables:** <list + why fixed at deploy, or "none">
- **Auxiliary module:** <none | name + rationale, authority model, and upgrade controls>

## Standing approvals & declared exceptions

<None, or describe each standing approval with its protocol rationale, bounded spender,
recovery behavior, and focused test evidence. Temporary approvals should return to zero
in the same transaction.>

## Dependencies

<None, or: exact upstream repo URL + commit to pin, why it must be vendored rather
than represented by a minimal interface, and any new RateLimitHelpers make*Key shape
needed.>

## Attack surface and test evidence

- **Mutable third-party reads feeding keys/checks:** <e.g. vault.asset(); describe how
  identity changes are handled and the focused test that would provide useful evidence>
- **Async/multi-step state a rogue allocator could grief:** <describe or n/a>
- **Value-manipulation surface (donation/inflation/rounding):** <describe or n/a>
- **Preferred evidence:** <pinned-fork scenarios where feasible; authorization,
  reentrancy, unconfigured and exact-boundary limits, receivers and balances, approval
  cleanup, events, price bounds, and paired-limit behavior relevant to this design>
- **Mock limitations:** <what any mocks make testable and what they do not prove, or n/a>

## Operational requirements

<Deployment-order constraints, seeding, rate-limit configuration guidance for
governance, monitoring hooks. Deploy scripts are out of scope for the facet PR.>
