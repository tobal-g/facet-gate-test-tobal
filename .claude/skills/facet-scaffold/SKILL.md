---
name: facet-scaffold
description: Create a focused PAU facet starting structure from an agreed integration design. Use after maintainers have enough design context to begin implementation.
---

# Facet Scaffold

Create the smallest useful starting structure for the integration. Repository examples
are defaults, not rigid templates; adapt them to the protocol while preserving the
custody and storage invariants in `standards/FACET_RULEBOOK.md`.

## Before Editing

1. Read `REVIEW.md`, `standards/FACET_RULEBOOK.md`, and the integration design.
2. Confirm the intended functions, roles, chains, rate-limit identities, receivers,
   approvals, protocol addresses, trust assumptions, and recovery behavior.
3. If material policy is unresolved, ask maintainers before generating a large surface.

## References

- `src/facets/erc4626/`: common stateful deposit/withdraw pattern
- `src/facets/transfer-asset/`: minimal stateless pattern
- `src/facets/wrap-proxy-eth/`: constructor and immutable pattern
- `src/facets/weeth/` and `src/facets/otc/`: auxiliary module patterns
- `test/mainnet-fork/Aave.t.sol`: fork-test organization

## Scaffold

For `<Name>` in `src/facets/<dir>/`, add only what the integration needs:

1. `I<Name>Facet.sol` with the external surface, events, and complete NatSpec.
2. `<Name>Facet.sol` inheriting the interface and `Facet`, with typed external protocol
   calls, `VERSION`, appropriate role and reentrancy guards, and zero-checked immutables
   when the instance is bound to fixed deployments.
3. ERC-7201 storage only when the facet needs state. Use
   `sky.pau.storage.<Name>Facet.v1`, derive the slot independently, and verify it with
   `checks/check_storage.py` rather than copying an existing constant.
4. Rate-limit key constants and pure getters that identify the actual asset, venue,
   route, recipient, or other mutable identity used by allocator paths.
5. Targeted integration and fork-test files, dispatch wiring, and version coverage.
   Start with authorization, unconfigured keys, exact boundaries, balances, receivers,
   approvals, events, slippage, and recovery paths relevant to this protocol.
6. `docs/<NAME>_INTEGRATION.md` describing trust, flows, keys, approvals, setup, failure
   modes, monitoring, and recovery. Update shared threat or operational documents when
   the facet introduces a reusable assumption.
7. Only dependencies justified by the design, pinned to the intended upstream source.

Do not generate failing placeholder bodies or exhaustive boilerplate that obscures the
integration's real risks. Build early, then implement and test in small increments.
