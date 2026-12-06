# Add bulk quantity pricing tiers

- **Task ID:** `0e41093b0f4f`
- **Template:** `bulk_pricing_tiers`
- **Type:** `feature`
- **Category:** `pricing`
- **Difficulty:** `medium` (score: 6.46)

## Requirements

- **REQ-1**: `PricingService.tiered_line_total_cents(unit_price_cents, quantity, tier_quantity=None)` applies bulk percentage discounts based on effective quantity.
- **REQ-2**: Bulk tiers use a 3-tier schedule: quantity 5..9 receives a 10% discount, quantity >= 10 receives a 20% discount, and quantities below 5 receive 0% discount.
- **REQ-3**: Tier qualification is evaluated per individual order line independently.
- **REQ-4**: Discount amounts in cents are rounded using floor integer rounding (`(raw * pct) // 100`).
- **REQ-5**: `PricingService.subtotal_cents(lines, products=None)` and `OrderService.checkout(cart_id)` honor bulk pricing tiers when computing `Order.subtotal_cents` and `Order.total_cents`.
- **REQ-6**: Existing single-unit and sub-threshold (< 5) pricing behavior remains unchanged.

## Interface Contract

- `shoplite/pricing.py`:
  - `PricingService.tiered_line_total_cents(unit_price_cents: int, quantity: int, tier_quantity: int | None = None) -> int`
  - `PricingService.subtotal_cents(lines: list[OrderLine], products: dict[str, Product] | None = None) -> int`
- `shoplite/orders.py`:
  - `OrderService.checkout(cart_id: str) -> Order` passes catalog products to `PricingService.subtotal_cents`.

## Files to Inspect / Modify

- `shoplite/orders.py`
- `shoplite/pricing.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
