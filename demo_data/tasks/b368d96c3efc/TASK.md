# Add discount code support to checkout

- **Task ID:** `b368d96c3efc`
- **Template:** `discount_codes`
- **Type:** `feature`
- **Category:** `pricing`
- **Difficulty:** `hard` (score: 14.00)

## Requirements

- **REQ-1**: Shop admins can create a discount code via `app.discounts.create_code(...)`.
- **REQ-2**: `OrderService.checkout(cart_id, discount_code=None)` accepts an optional `discount_code`; when omitted or `None`, behavior is identical to baseline (`discount_cents` is 0).
- **REQ-3**: A percent code of 20% reduces the subtotal by floor(subtotal * 20 / 100) cents, stored in `Order.discount_cents`, with `Order.total_cents = subtotal - discount + tax` (`tax_cents` stays 0).
- **REQ-4**: Discount code lookup is case-sensitive.
- **REQ-5**: Looking up an unknown discount code raises `InvalidDiscount("unknown")`.
- **REQ-6**: The discount amount never exceeds the cart subtotal (`Order.total_cents` is never negative).
- **REQ-7**: If checkout fails for any reason (invalid code or `OutOfStock`), no inventory stock is reserved and no discount use is consumed.
- **REQ-9**: A discount code may be used at most 3 time(s) across successful orders; further attempts raise `InvalidDiscount("exhausted")`. Failed checkouts do not consume a use.
- **REQ-10**: Expired codes (`clock.now() >= expires_at` using the injected `Clock`) raise `InvalidDiscount("expired")`.

## Interface Contract

- `shoplite/errors.py`:
  - `InvalidDiscount(ShopError)` — `__init__(self, reason: str)` storing `self.reason` in `{"unknown", "expired", "exhausted", "min_subtotal"}`.
- `shoplite/discounts.py`:
  - `DiscountService(repo, clock)`
  - `DiscountService.create_code(code: str, kind: str, value: int, min_subtotal_cents: int = ..., max_uses: int | None = None, expires_at: datetime | None = None) -> None`
- `shoplite/app.py`:
  - `App` gains attribute `discounts: DiscountService` wired in `build_app`.
- `shoplite/orders.py`:
  - `OrderService.checkout(cart_id: str, discount_code: str | None = None) -> Order`

## Files to Inspect / Modify

- `shoplite/app.py`
- `shoplite/discounts.py`
- `shoplite/errors.py`
- `shoplite/orders.py`
- `shoplite/repository.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
