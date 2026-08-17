# Facet Review Guidance

This document collects the repository's security knowledge and preferred facet
patterns. It guides authors and reviewers; it is not a mechanical acceptance
contract. Maintainers decide what the protocol should support and whether the
evidence in a particular pull request is sufficient.

Read this with `REVIEW.md`, `standards/ADVERSARIAL_REVIEW.md`, and the relevant
architecture, threat-model, security, rate-limit, integration, and specification
documents. Existing facets are useful evidence, not immutable templates:

- `src/facets/erc4626/` shows the common stateful deposit/withdraw pattern.
- `src/facets/transfer-asset/` shows a minimal stateless facet.
- `src/facets/wrap-proxy-eth/` shows constructor and immutable usage.
- `test/mainnet-fork/Aave.t.sol` shows the usual fork-test organization.

## Security Invariants

These properties define the custody boundary. A reviewer should raise a concrete
finding when code evidence shows one is broken. If an integration appears to need
a different security model, ask maintainers to confirm that model rather than
silently treating a repository precedent as authorization.

### Controller Authority

- A facet runs by `delegatecall` from the `Controller`. While it runs, facet code
  is Controller code: it can write Controller storage and exercise the Controller's
  authority over the fund-holding `ALMProxy`.
- The allocator is assumed compromisable. Review the worst outcome available to a
  caller with `ALLOCATOR_ROLE`, not only the intended happy path.
- Facets route protocol and value-moving external interactions through
  `ALMProxy.doCall` or `ALMProxy.doCallWithValue`. A facet must not use
  `doDelegateCall`; doing so would execute external code in the custody contract's
  context.
- Every state-changing entry point needs an appropriate inherited role check and
  reentrancy protection. A facet must not add a path that edits the shared access
  control system or invents a caller-controlled authorization substitute.

### Bounded Value Movement

- No allocator-controlled call may create an unbounded or unconfigured value exit.
  Enumerate transfers, deposits, swaps, bridges, ETH calls, burns, standing
  allowances, and asynchronous settlement paths.
- An outbound path normally uses the enforcing `_decreaseRateLimit` variant. The
  key must identify the actual asset, venue, recipient, pool, route, or other
  allocator-controlled parameters that determine where value goes, and the amount
  must cover the value actually exposed.
- A configured key is both a budget and a whitelist. A constant or incomplete key
  for a variable target can turn governance configuration for one venue into access
  to another.
- A rate-limit existence check bounds no amount. It is appropriate only when the
  operation cannot send value outside the intended custody or governance-controlled
  destination.
- Receivers, recipients, and `onBehalfOf` values should resolve to the `ALMProxy`.
  Asynchronous and cross-chain integrations may use governance-configured remote or
  settlement addresses, but not raw allocator-selected destinations.
- Typed `abi.encodeCall` payloads are preferred. Raw allocator-supplied target and
  calldata forwarding requires exceptional scrutiny because it can expose all
  Controller authority.

### Storage Isolation

- Facet state uses an ERC-7201 namespace of the form
  `sky.pau.storage.<Name>Facet.v1`, with constants and immutables outside that
  storage domain only when appropriate.
- Recompute the namespace slot from the declared string. Do not trust a copied slot
  constant. Check it against shared Controller storage, reentrancy storage, and all
  other facet namespaces. `checks/check_storage.py` can provide evidence, but the
  reviewer remains responsible for interpreting its result.
- Facet storage holds integration configuration and risk parameters, not custody
  accounting that belongs to the `ALMProxy` or external protocol.

### Atomic Safety

- Temporary ERC-20 approvals should be cleared in the same transaction. Any
  deliberate standing approval is an exposure path and needs explicit protocol
  rationale, a bounded spender, recovery behavior, and focused tests.
- ETH flows forward the intended amount and do not leave unexplained value in the
  Controller. Confirm any sweep or wrapping behavior against the actual custody
  location.
- Price-bearing operations need caller or governance bounds appropriate to the
  integration. Confirm units, rounding direction, exact boundary behavior, and the
  effect of stale or unset configuration.
- Amounts received should usually be measured with balance deltas rather than
  trusted external return values. Where protocol behavior makes another method
  necessary, verify the assumption against deployed code and tests.
- Treat arbitrary storage writes, inline assembly outside the namespaced-storage
  accessor, contract creation, `selfdestruct`, `tx.origin`, and signature-based
  substitutes for inherited authorization as high-risk authority expansion.

## Preferred Patterns

These are repository defaults, not automatic findings. Departures can be reasonable
when the code, protocol behavior, deployment state, and maintainer intent support
them. Reviewers should explain the risk created by a departure rather than cite
formatting or precedent alone.

### Source Shape

- Put a facet and its interface in `src/facets/<dir>/`, inherit the facet interface
  and `Facet`, expose `VERSION`, and keep full external NatSpec on the interface.
- Use named imports and minimal typed interfaces for external protocol calls.
- Put fixed protocol addresses in zero-checked immutables when one facet instance is
  intentionally bound to one deployment.
- Follow nearby naming, sections, events, and require-string conventions when they
  improve readability. A harmless stylistic difference is a suggestion, not a
  security finding.
- Keep events useful for operations. Prefer one clear event for each state-changing
  action, with identifiers indexed and amounts represented in their actual units.

### Rate Limits And Approvals

- Derive runtime keys through `RateLimitHelpers` and expose pure key getters when
  operations or deployment tooling need them. Include every mutable identity
  component that can redirect an entry path.
- Reverse operations often consume an exit limit and opportunistically restore the
  paired entry limit with `_tryIncreaseRateLimit`. This is a common risk model, not a
  universal symmetry requirement.
- Use `ApproveLib.approve` for ERC-20 allowances and return temporary allowances to
  zero after the external interaction.
- Keep governance configuration fail-closed where an unset safety parameter would
  otherwise weaken an allocator-facing operation. Do not assume that every maximum
  must also be enforced in the facet when governance deployment tooling can safely
  own the boundary; ask which layer owns the policy.

### Specifications And Documentation

- For a new integration, a focused `specs/<dir>.md` before implementation is the
  preferred way to agree on authority, assets, chains, rate-limit keys, receivers,
  trust assumptions, and operational setup.
- Compare code with the approved design, but do not turn historical sequencing into
  a universal law. Existing or time-sensitive work may have an explicitly accepted
  documentation follow-up.
- An integration document should explain protocol trust, function flows, key and
  refill behavior, approvals, configuration order, failure modes, monitoring, and
  recovery. Update the threat model when the integration creates a new reusable
  protocol assumption.
- Dependencies should be pinned to the intended upstream source and justified by
  actual use. Prefer small in-file protocol interfaces when a full dependency is not
  needed.

### Testing

- Exercise the integrated protocol on pinned forks where feasible. Mocks are useful
  for adversarial states that cannot be produced safely on a fork, but tests should
  state what the mock does not prove.
- Cover authorization, reentrancy, unconfigured keys, exact rate-limit boundaries,
  receiver and balance changes, approval cleanup, events, slippage or exchange-rate
  boundaries, and paired-limit behavior that the facet actually implements.
- Assert success through real deployment role holders where practical. Avoid test
  setup that grants local callers authority or writes core storage in a way that
  bypasses the production path under test.
- Test both sides of meaningful boundaries. Use exact assertions unless the protocol
  has a documented rounding range, and make sure test names match their assertions.
- Coverage is evidence of exercised code, not proof of safety. Focus review on
  whether tests would fail for the concrete custody and authority mistakes at issue.

## Review Questions

Use these questions to investigate a facet. The answers may produce a finding, a
policy question, a suggestion, or no comment.

### Authority And Reachability

1. Which selectors dispatch to this facet, and do call and delegate signatures
   decode the same arguments?
2. Who can call each entry point, including through sibling Controllers sharing one
   `ALMProxy`?
3. What Controller storage can each path read or write?
4. Can any target, payload, receiver, spender, module, or protocol identity be chosen
   or changed by the allocator or a mutable external read?
5. Does governance already have a direct path for an admin operation, making a facet
   passthrough unnecessary?

### Custody And Limits

1. List every statement that can move value or leave an allowance. Where can value
   end up, and how much can a compromised allocator expose?
2. Does each enforcing key include the parameters that actually select the venue and
   asset? What happens if an external registry remaps one of those parameters?
3. Are entry and exit keys intentionally symmetric or asymmetric? Does a failure
   preserve recovery, or can it strand a position?
4. Do refills increase only the intended paired budget? Can fees, rounding, rebasing,
   or external return values make the accounted amount smaller than the exposure?
5. Are all temporary approvals cleared on success, and does a revert preserve the
   expected atomic cleanup?

### Protocol And Operations

1. Which assumptions depend on deployed bytecode, token behavior, pool seeding,
   off-chain settlement, or governance ownership?
2. Which parameters must be configured together, and can partial configuration open
   an unsafe path or block the only exit?
3. Are slippage, price, and decimal conversions applied in the correct direction at
   exact boundaries?
4. Can another existing facet already provide the requested operation? Trace the
   actual interface and guards before claiming either duplication or coverage.
5. Which risks are deliberately accepted by the threat model, such as temporary
   denial of service or bounded slippage, and which remain capital-loss paths?

### Evidence Quality

1. Do tests reach real code and real authority, or do a mock, prank, or helper make
   the assertion pass vacuously?
2. Are all moved balances, rate-limit changes, allowances, events, and relevant
   storage effects asserted?
3. Do documentation claims match the final code and deployed protocol behavior?
4. Did another reviewer already raise the same point? Add evidence to that discussion
   rather than opening a duplicate thread.

## Accepted Reasoning

These principles generalize maintainer decisions without turning individual pull
requests into permanent exceptions.

- **Preserve a safe exit even when entry identity changes.** PR #215 accepted an
  Aave V4 deposit key that includes mutable reserve identity while the withdraw key
  uses the stable position identity. After a reserve remap, withdrawal remains
  available and restoring the old deposit capacity may safely no-op. Entry and exit
  key symmetry is therefore not required when asymmetry is the fail-safe direction.
- **Separate facet enforcement from governance configuration.** A boundary can be
  owned by deployment tooling or a governance spell when the allocator cannot weaken
  it and the resulting runtime behavior remains safe. Ask which layer owns the policy
  and test the exact boundary before insisting on a facet-level check.
- **Trace existing paths before recommending reuse.** PR #216 showed that an existing
  Uniswap V4 swap path did not automatically support hooked pools: its interface and
  pool lookup mattered. Reviewers should verify reachability in code, ask maintainers
  whether a shared or integration-specific path is desired, and revise the comment
  when the trace disproves the initial assumption.
- **Governance capability need not be duplicated in a facet.** If governance can call
  a protocol directly through its established authority, admin passthroughs may add
  Controller surface without adding recovery value. Whether to expose one is a
  protocol-design question, not a house-style rule.
- **Process guidance is contextual.** PRs #215 and #218 accepted documentation work as
  a follow-up and removed a retrospective spec for an already implemented facet.
  Spec-first remains a useful default for new work, but historical timing alone is
  not evidence of a security defect.
- **Code evidence can overturn a review comment.** A maintainer explanation is useful
  context, not automatic proof. Re-check the path; if the explanation is supported,
  plainly retract or narrow the earlier finding and apply the corrected conclusion to
  the rest of the review.

Add or revise accepted reasoning through a normal reviewed pull request when a lesson
is reusable. Prefer clarifying an existing principle over appending a transcript of
one-off decisions.
