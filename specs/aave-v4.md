---
facet: AaveV4Facet
dir: aave-v4
chains: [mainnet]
integration_doc: AAVEV4_INTEGRATION.md
dependencies: [grove-address-registry]
---

# Aave V4 Integration Spec

## Summary

`AaveV4Facet` supplies assets held by the `ALMProxy` to, and withdraws supplied
positions from, Aave V4 Hub-and-Spoke markets. Each market is identified by an
allocator-supplied `(spoke, reserveId)` pair, with governance-configured slippage and
rate limits controlling whether the pair can move funds.

## External protocol

- **Protocol:** [Aave V4](https://github.com/aave/aave-v4), using its Hub-and-Spoke
  supply accounting. A market has no receipt/aToken; the Spoke reports the proxy's
  supplied-assets position.
- **Contracts touched:** Ethereum mainnet Aave V4 Core Hub
  `0xCca852Bc40e560adC3b1Cc58CA5b55638ce826c9`, Main Spoke
  `0x94e7A5dCbE816e498b89aB752661904E2F56c485`, and Forex Spoke
  `0xD8B93635b8C6d0fF98CbE90b5988E3F2d1Cd9da1`. The initial tested markets are Main
  Spoke WETH reserve `0` (Core Hub asset `0`), Main Spoke USDC reserve `7` (Core Hub
  asset `5`), and Forex Spoke USDC reserve `1` (Core Hub asset `5`). WETH is
  `0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2`; USDC is
  `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48`.
- **Audited/battle-tested status:** Aave publishes V4 audit and formal-verification
  reports from Blackthorn, Trail of Bits, ChainSecurity, and Certora in the
  [Aave V4 audits directory](https://github.com/aave/aave-v4/tree/main/audits). The
  mainnet fork target for this integration is block `25,574,000`.
- **Trust assumptions:** Configured Aave V4 Spokes and Hubs, their governance and any
  upgrade authority are trusted to preserve the expected interfaces, reserve layout,
  authorization, accounting, and receiver semantics. In particular, a Spoke must
  report an honest `underlying`, `hub`, `assetId`, and supplied-assets position; use
  the reported Hub and asset for the actual supply; pull no more than its exact
  temporary allowance; and send withdrawals to its caller, the `ALMProxy`. The Hub's
  deficit and internal share accounting must be honest. Direct Controller reads and
  calls made through the proxy must not return caller-dependent metadata or accounting.
  Aave governance can mutate reserve metadata and implementations, so operational
  monitoring and rate-limit reconfiguration are part of the trust boundary.
- **House-constraint check:** Only standard, non-rebasing ERC-20 assets with at least 6
  decimals are supported. Fee-on-transfer tokens, tokens with malicious callbacks, and
  tokens whose `balanceOf` or approval behavior is non-standard are unsupported. The
  facet does not use a price oracle or assume that distinct stablecoins exchange 1:1.
  The Hub must have sufficient seeded liquidity for withdrawals. Aave V4's internal
  Hub accounting, rather than raw token balances, is assumed to make direct donations
  inert to the supply share price; the mainnet tests exercise this assumption.

## Functions

### `setMaxSlippage(address spoke, uint256 reserveId, uint256 maxSlippage)`

- **Role:** `DEFAULT_ADMIN_ROLE`.
- **Value direction:** Configuration.
- **Rate limit:** None.
- **Refill:** Not applicable.
- **Loss bounds:** Stores `maxSlippage` for the exact `(spoke, reserveId)` market.
  Despite its name, this value is the minimum acceptable credited-position ratio in
  1e18 precision, where higher is stricter. `spoke` must be nonzero and
  `maxSlippage < 1e18`. Zero is a valid stored value and disables deposits for that
  market; `1e18` is intentionally invalid because accrued share prices and rounding can
  make an exact 1:1 position-delta requirement unsatisfiable.
- **External calls:** None. The setter does not validate that `spoke` has code, that the
  reserve exists, or that its metadata matches a registry entry.
- **Zero-amount semantics:** Not applicable.

### `deposit(address spoke, uint256 reserveId, uint256 amount)`

- **Role:** `ALLOCATOR_ROLE`.
- **Value direction:** Outbound from the `ALMProxy` into the Aave V4 reserve reported by
  `spoke`.
- **Rate limit:** Constant `LIMIT_AAVE_V4_DEPOSIT`; key derivation
  `makeAddressUint256AddressKey(_LIMIT_DEPOSIT, spoke, reserveId, underlying)`, where
  `underlying` is read from `spoke.getReserve(reserveId)`. It performs an enforcing
  `_decreaseRateLimit(key, amount)` before approval and supply. The requested amount,
  rather than the measured position increase or token-balance spend, is charged.
- **Refill:** None. This is the outbound leg.
- **Loss bounds:** A nonzero stored `maxSlippage` is mandatory. Let `positionBefore` and
  `positionAfter` be `spoke.getUserSuppliedAssets(reserveId, proxy)` around the supply.
  The checked position delta must satisfy
  `positionAfter - positionBefore >= floor(amount * maxSlippage / 1e18)`. The facet
  ignores Aave's returned shares and supplied amount. The multiplication and subtraction
  use checked arithmetic. Rounding can make the threshold zero for small amounts or low
  configured ratios.
- **Deficit guard:** Before decreasing the rate limit, the facet reads the reserve's
  dynamically reported `hub` and `assetId`, then requires
  `hub.getAssetDeficitRay(assetId) == 0`. Any nonzero RAY deficit, including one unit,
  blocks the deposit. There is no tolerance or admin override, and the deficit is not
  rechecked during or after supply.
- **External calls:** The Controller reads `spoke.getReserve`,
  `hub.getAssetDeficitRay`, and the proxy's supplied-assets position. Through the
  `ALMProxy`, it grants `spoke` an exact `amount` allowance of the reported underlying,
  then calls `spoke.supply(reserveId, amount, proxy)`. The `ALMProxy` is the payer,
  `onBehalfOf`, and position owner. After successful position-delta validation, the
  allowance is reset to zero in the same atomic transaction.
- **Zero-amount semantics:** The facet does not reject zero. It first requires nonzero
  configured slippage, a zero deficit, and an existing deposit rate limit, then calls the
  Spoke. The supported Aave V4 implementation rejects a zero addition with
  `InvalidAmount()` in
  [`Hub._validateAmount`](https://github.com/aave/aave-v4/blob/2524fe4018a42750300e114f2a8c4355df62a878/src/hub/Hub.sol#L814-L834).

### `withdraw(address spoke, uint256 reserveId, uint256 amount)`

- **Role:** `ALLOCATOR_ROLE`.
- **Value direction:** Returning to the `ALMProxy` from the supplied Aave V4 position.
- **Rate limit:** Constant `LIMIT_AAVE_V4_WITHDRAW`; key derivation
  `makeAddressUint256Key(_LIMIT_WITHDRAW, spoke, reserveId)`. After the Spoke call, the
  facet performs an enforcing `_decreaseRateLimit(key, amountWithdrawn)`, where
  `amountWithdrawn` is the checked increase in the proxy's reported-underlying balance.
  A missing or exceeded withdraw limit reverts the entire transaction, including the
  preceding Aave withdrawal.
- **Refill:** Calls
  `_tryIncreaseRateLimit(getDepositRateLimitKey(spoke, reserveId, underlying),
  amountWithdrawn)`. The refill uses the underlying reported at withdrawal time, includes
  elapsed linear refill, is capped by the configured deposit maximum, and silently skips
  an unconfigured deposit key. It does not create a new deposit limit.
- **Loss bounds:** There is no withdraw-side minimum output or stored slippage check. The
  returned value, event amount, withdraw-limit decrease, and deposit-limit refill all use
  the measured proxy balance increase rather than the requested amount or Aave's return
  tuple.
- **External calls:** The Controller reads `spoke.getReserve(reserveId).underlying` and
  snapshots `underlying.balanceOf(proxy)`. Through the `ALMProxy`, it calls
  `spoke.withdraw(reserveId, amount, proxy)`, with the proxy as caller, `onBehalfOf`,
  position owner, and sole receiver under the supported Aave semantics. It then reads the
  ending token balance and ignores Aave's returned shares and amount. No approval is used.
- **Zero-amount semantics:** The facet does not reject zero and calls the Spoke before
  checking the withdraw limit. The supported Aave V4 implementation rejects a zero
  removal with `InvalidAmount()` in
  [`Hub._validateAmount`](https://github.com/aave/aave-v4/blob/2524fe4018a42750300e114f2a8c4355df62a878/src/hub/Hub.sol#L814-L834), so the call reverts
  before the facet reaches its withdraw-limit decrease.
- **Full withdrawal:** `type(uint256).max` is the canonical full-withdraw sentinel. Aave
  may also cap any request above the currently withdrawable position to a full withdrawal;
  accounting and limits always use the amount actually received.

### `getMaxSlippage(address spoke, uint256 reserveId)`

- **Role:** None; unrestricted view helper.
- **Value direction:** None.
- **Rate limit:** None.
- **Refill:** Not applicable.
- **Loss bounds:** Returns the stored 1e18-precision minimum credited-position ratio for
  `(spoke, reserveId)`. Zero means deposits are disabled.
- **External calls:** None.
- **Zero-amount semantics:** Not applicable.

### `getDepositRateLimitKey(address spoke, uint256 reserveId, address underlying)`

- **Role:** None; public pure helper.
- **Value direction:** None.
- **Rate limit:** Returns
  `makeAddressUint256AddressKey(keccak256("LIMIT_AAVE_V4_DEPOSIT"), spoke, reserveId,
  underlying)`, equivalent to `keccak256(abi.encode(prefix, spoke, reserveId,
  underlying))`.
- **Refill:** Not applicable.
- **Loss bounds:** Not applicable.
- **External calls:** None.
- **Zero-amount semantics:** Not applicable.

### `getWithdrawRateLimitKey(address spoke, uint256 reserveId)`

- **Role:** None; public pure helper.
- **Value direction:** None.
- **Rate limit:** Returns
  `makeAddressUint256Key(keccak256("LIMIT_AAVE_V4_WITHDRAW"), spoke, reserveId)`,
  equivalent to `keccak256(abi.encode(prefix, spoke, reserveId))`.
- **Refill:** Not applicable.
- **Loss bounds:** Not applicable.
- **External calls:** None.
- **Zero-amount semantics:** Not applicable.

### Shared `IFacet` getters

`DEFAULT_ADMIN_ROLE()`, `ALLOCATOR_ROLE()`, and `VERSION()` are inherited pure getters.
`VERSION()` returns `"1.0.0"`. They perform no external calls or value movement.

## Events

- `AaveV4Deposit(address indexed spoke, uint256 indexed reserveId, uint256 amount)` is
  emitted with the requested deposit amount.
- `AaveV4MaxSlippageSet(address indexed spoke, uint256 indexed reserveId, uint256
  maxSlippage)` is emitted after each successful setting, including zero and overwrites.
- `AaveV4Withdraw(address indexed spoke, uint256 indexed reserveId, uint256
  amountWithdrawn)` is emitted with the measured increase in the proxy's underlying
  balance.

## Fund-exit map

| # | Path | Destination | Bounded by |
|---|------|-------------|------------|
| 1 | Exact temporary underlying approval followed by `ALMProxy.doCall(spoke, spoke.supply(reserveId, amount, proxy))` | Configured Aave V4 Spoke pulls the underlying into its reported Hub; proxy owns the resulting position | `LIMIT_AAVE_V4_DEPOSIT`, per `(spoke, reserveId, reported underlying)`, decreased by requested `amount` |

`withdraw` returns underlying to the proxy and is not a fund-exit path. There are no ETH
movements, arbitrary calldata parameters, alternate receivers, or other outbound paths.

## Storage & constructor

- **ERC-7201 storage fields:** Namespace `sky.pau.storage.AaveV4Facet.v1` contains only
  `mapping(address spoke => mapping(uint256 reserveId => uint256 maxSlippage))
  maxSlippages`. The value is an admin-configured risk parameter, not fund accounting.
- **Immutables:** None.
- **Constructor:** None.
- **Auxiliary module:** None.

## Standing approvals & declared exceptions

None. Deposits grant the Spoke only the exact requested underlying allowance and reset it
to zero after supply and validation in the same atomic call. Any failure, including the
post-supply checks or approval reset, reverts the complete transaction.

## Dependencies

- `grove-address-registry`: pin
  [`https://github.com/grove-labs/grove-address-registry`](https://github.com/grove-labs/grove-address-registry)
  at commit `6a51b96aa920b4b45b5c70e2e76f0529bd4f4103`. The dependency provides the Aave V4
  mainnet Hub and Spoke addresses used by fork tests. This revision is required because
  the prior pinned registry revision does not contain those addresses; using the
  versioned registry avoids duplicating canonical deployment constants in tests.
  Production integration uses typed local interface shims rather than vendoring Aave V4
  contracts.
- `RateLimitHelpers` adds `makeAddressUint256Key(bytes32,address,uint256)` and
  `makeAddressUint256AddressKey(bytes32,address,uint256,address)`, both using
  `keccak256(abi.encode(...))`, for the withdraw and deposit key shapes respectively.

## Attack surface (drives T-4 required tests)

- **Mutable third-party reads feeding keys/checks:** `spoke.getReserve(reserveId)` supplies
  the deposit key's `underlying` and the deficit check's `hub` and `assetId`. The same
  read supplies the withdrawal balance-accounting token and refill-key underlying. An
  underlying change rotates the underlying-specific deposit key, so the new underlying
  requires a new key. A `hub` or `assetId` change with the same underlying reuses the
  existing deposit budget. Max slippage and the withdraw key always remain attached only
  to `(spoke, reserveId)`, and withdrawal refills only the key for the currently reported
  underlying. Tests must cover each reserve metadata mutation and caller-dependent or
  inconsistent metadata.
- **Mutable accounting reads:** Deposit slippage trusts the difference between two
  `getUserSuppliedAssets` reads. Withdrawal accounting trusts the difference between two
  underlying `balanceOf(proxy)` reads. Tests must establish that return tuples cannot
  substitute for these measured deltas and that decreasing deltas revert.
- **Async/multi-step state a rogue allocator could grief:** None inside the facet. Supply,
  validation, approval cleanup, withdrawal, and rate-limit updates are atomic. A supplied
  Aave position persists in the external protocol between calls and remains subject to
  Aave governance, liquidity, pause, deficit, and upgrade risk.
- **Value-manipulation surface (donation/inflation/rounding):** Hub share accounting and
  `getUserSuppliedAssets` rounding determine the measured deposit credit. Tests must show
  that a raw underlying donation does not alter the Hub's internal liquidity/share
  accounting or inflate the share price, and must cover accrued share prices and rounding
  near the configured slippage boundary. Unrelated position or token-balance changes
  during a Spoke call would be included in the measured delta and are excluded by the
  trusted-protocol and standard-token assumptions.
- **Deficit semantics:** The zero-deficit check is global to the reported Hub asset, not
  specific to the selected Spoke, and applies only to deposit. Tests must cover a nonzero
  deficit and the exact-zero recovery condition.

## Operational requirements

1. Pin `grove-address-registry` to the declared revision and verify the Hub, Spoke,
   reserve, underlying, asset ID, decimals, and Reserve ABI layout against mainnet before
   deployment and whenever Aave upgrades or changes metadata.
2. Deploy the facet and wire `setMaxSlippage`, `deposit`, `withdraw`, `getMaxSlippage`,
   both rate-limit-key getters, and `VERSION` through the mainnet Controller integration.
3. For each enabled market, governance sets a nonzero `maxSlippage` below `1e18`, sets a
   deposit rate limit for the exact `(spoke, reserveId, underlying)` key, and sets a
   withdraw rate limit for `(spoke, reserveId)`. An unconfigured key is deny-by-default.
4. Configure only reviewed Aave V4 Spokes and reserves using supported standard tokens.
   The facet has no independent chain, Spoke, Hub, reserve, or token allowlist; safety
   depends on governance configuration and the exact rate-limit keys.
5. Confirm the reported Hub asset has zero deficit before allocating, seed/fund the
   `ALMProxy` with the underlying, and ensure the Hub has withdrawal liquidity.
6. Monitor Aave governance and upgrades, reserve metadata, Hub deficits, liquidity,
   `AaveV4Deposit`, `AaveV4Withdraw`, `AaveV4MaxSlippageSet`, and rate-limit events.
7. If reserve metadata changes, disable obsolete keys and configure the new
   underlying-specific deposit key only after reassessing the market. To disable new
   deposits, set max slippage or the deposit rate limit to zero; retain an appropriate
   withdraw limit for risk-reducing exits.
