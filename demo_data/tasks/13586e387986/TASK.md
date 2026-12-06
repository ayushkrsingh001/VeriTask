# Refactor pricing into an injectable PricingStrategy protocol

- **Task ID:** `13586e387986`
- **Template:** `refactor_pricing_strategy`
- **Type:** `refactor`
- **Category:** `pricing`
- **Difficulty:** `medium` (score: 5.06)

## Requirements

- **REQ-1**: Define a runtime-checkable `PricingStrategy` `Protocol` in `shoplite/pricing.py` with methods `line_total_cents(unit_price_cents, quantity) -> int` and `subtotal_cents(lines) -> int`.
- **REQ-2**: Implement `FlatPricing` in `shoplite/pricing.py` satisfying `PricingStrategy` with standard unit-price multiplication and line summation.
- **REQ-3**: Refactor `PricingService` to delegate calculations to an optional `PricingStrategy` (defaulting to `FlatPricing()`) while preserving full backward compatibility.
- **REQ-4**: `OrderService` provides `set_pricing_strategy(strategy: PricingStrategy) -> None` so callers can replace the active pricing strategy after construction.- REQ-5: `OrderService.checkout` uses the active `PricingStrategy` when computing `Order.subtotal_cents` and `Order.total_cents`.
- **REQ-6**: All existing ShopLite pricing and order behaviors remain intact.

## Interface Contract

- `shoplite/pricing.py`:
  - `PricingStrategy(Protocol)` (decorated with `@runtime_checkable`)
  - `FlatPricing` implementing `PricingStrategy`
  - `PricingService(strategy: PricingStrategy | None = None)`
- `shoplite/orders.py`:
  - `OrderService.set_pricing_strategy(strategy: PricingStrategy) -> None`

## Files to Inspect / Modify

- `shoplite/orders.py`
- `shoplite/pricing.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
