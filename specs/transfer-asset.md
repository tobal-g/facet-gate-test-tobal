---
facet: TransferAssetFacet
dir: transfer-asset
chains: [mainnet, base]
integration_doc: TRANSFER_ASSET_INTEGRATION.md
dependencies: []
---

# TransferAsset Integration Spec

## Summary

`TransferAssetFacet` transfers a configured ERC-20 asset from the `ALMProxy` to a
configured destination. Governance enables and bounds each `(asset, destination)` pair
with a dedicated rate limit, so an allocator cannot use the generic transfer operation
for an unconfigured token or recipient.

## External protocol

- **Protocol:** No single external protocol. The facet calls the ERC-20 `transfer`
  function on governance-approved token contracts.
- **Contracts touched:** The allocator supplies the ERC-20 `asset` and `destination` on
  mainnet or Base. Both values are bound into the rate-limit key and therefore require
  governance configuration before use. The call originates from the `ALMProxy`, which
  holds the tokens.
- **Audited/battle-tested status:** Not applicable to a single protocol. Governance is
  responsible for assessing each token and destination before configuring its key.
- **Trust assumptions:** Configured assets implement standard ERC-20 transfer behavior.
  A successful transfer either returns no data or one ABI-encoded `true`; `false` or
  non-standard return data causes the operation to revert. Configured destinations are
  trusted recipients approved through rate-limit configuration. Token admin powers,
  pausing, blacklisting, or malicious token callbacks remain risks of the configured
  token and must be assessed before enabling it.
- **House-constraint check:** Governance configures only standard, non-rebasing ERC-20
  assets with at least 6 decimals. Fee-on-transfer tokens are unsupported because the
  rate limit accounts for the requested transfer amount rather than the recipient's
  balance delta. There is no price, oracle, vault, donation, inflation, or pool-seeding
  dependency.

## Functions

### `transfer(address asset, address destination, uint256 amount)`

- **Role:** `ALLOCATOR_ROLE`.
- **Value direction:** Outbound from the `ALMProxy` to the configured destination.
- **Rate limit:** Constant `LIMIT_ASSET_TRANSFER`; key derivation
  `makeAddressAddressKey(_LIMIT_TRANSFER, asset, destination)` in `(asset, destination)`
  order; enforcing `_decreaseRateLimit(key, amount)` before the external call.
- **Refill:** None. A direct transfer is a terminal outbound movement with no reverse
  operation in this facet.
- **Loss bounds:** The configured rate limit is the amount bound. There is no price or
  exchange-rate operation and therefore no slippage parameter.
- **External calls:**
  `IALMProxy(proxy).doCall(asset, abi.encodeCall(IERC20Like.transfer,
  (destination, amount)))`. The destination is allocator-supplied but usable only when
  governance has configured the exact `(asset, destination)` key.
- **Zero-amount semantics:** Allowed when the key is configured and the token accepts a
  zero transfer. It consumes zero rate limit and still requires a successful ERC-20
  response.

### `getTransferRateLimitKey(address asset, address destination)`

- **Role:** None; public pure helper.
- **Value direction:** None.
- **Rate limit:** Returns
  `makeAddressAddressKey(keccak256("LIMIT_ASSET_TRANSFER"), asset, destination)`.
- **Refill:** Not applicable.
- **Loss bounds:** Not applicable.
- **External calls:** None.
- **Zero-amount semantics:** Not applicable.

### Shared `IFacet` getters

`DEFAULT_ADMIN_ROLE()`, `ALLOCATOR_ROLE()`, and `VERSION()` are inherited pure getters.
`VERSION()` returns `"1.0.0"`. They perform no external calls or value movement.

## Events

`TransferAssetTransfer(address indexed asset, address indexed destination, uint256
amount)` is emitted after a successful transfer.

## Fund-exit map

| # | Path | Destination | Bounded by |
|---|------|-------------|------------|
| 1 | `ALMProxy.doCall(asset, IERC20Like.transfer(destination, amount))` | Governance-enabled `destination` | `LIMIT_ASSET_TRANSFER`, per `(asset, destination)`, decreased by `amount` |

There are no other fund exits, ETH movements, approvals, or external calls.

## Storage & constructor

- **ERC-7201 storage fields:** None.
- **Immutables:** None.
- **Constructor:** None.
- **Auxiliary module:** None.

## Standing approvals & declared exceptions

None. The facet does not approve any token allowance and has no standing-approval
exception.

## Dependencies

None. The facet uses the existing `makeAddressAddressKey` helper and declares the minimal
`IERC20Like` interface in its implementation.

## Attack surface (drives T-4 required tests)

- **Mutable third-party reads feeding keys/checks:** None. The key uses the `asset` and
  `destination` call arguments directly.
- **Async/multi-step state a rogue allocator could grief:** None. The rate-limit decrease
  and token transfer are atomic.
- **Value-manipulation surface (donation/inflation/rounding):** None. The facet performs
  no pricing or conversion. Non-standard, rebasing, or fee-on-transfer assets are outside
  the supported asset set.
- **Token behavior:** Tests cover tokens returning `false`, no return data, and malformed
  return data. A reverting token causes the complete Controller transaction, including
  the rate-limit decrease, to revert.

## Operational requirements

1. Deploy the facet and wire `transfer`, `getTransferRateLimitKey`, and `VERSION` through
   the Controller integration configuration for each target chain.
2. Grant the Controller its required authority on the `ALMProxy` and `RateLimits`.
3. Before allocators use a route, governance configures a finite rate limit for the exact
   `(asset, destination)` pair. Leaving the key unconfigured is the deny-by-default state.
4. Configure only supported standard ERC-20 assets and destinations whose custody and
   recovery properties governance has reviewed.
5. Fund the `ALMProxy` with the configured asset before transfer operations.
6. Monitor `TransferAssetTransfer` and `RateLimitDecreaseTriggered` events per route.
7. To disable a route, governance removes or zeroes the corresponding rate-limit
   configuration. No deployment seeding or standing approval is required.
