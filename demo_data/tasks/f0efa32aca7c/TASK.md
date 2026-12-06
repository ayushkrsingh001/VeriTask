# Add region-based tax calculation to checkout

- **Task ID:** `f0efa32aca7c`
- **Template:** `tax_calculation`
- **Type:** `feature`
- **Category:** `pricing`
- **Difficulty:** `hard` (score: 9.95)

## Requirements

- **REQ-1**: `TaxService` (exposed as `app.tax`) supports registering region rates (`set_rate(region, rate_bp)`) with default region `"US"` configured at 1250 basis points.
- **REQ-2**: `OrderService.checkout(cart_id, region=None, discount_cents=0)` computes `Order.tax_cents` when `region` is provided, and keeps `tax_cents = 0` when `region` is `None`.
- **REQ-3**: Unknown `region` values raise `NotFound`.
- **REQ-4**: Products in category `"books"` are tax-exempt and excluded from the taxable base.
- **REQ-5**: Tax is calculated on the taxable subtotal minus `discount_cents` (clamped at 0).
- **REQ-6**: Tax rounding uses integer bankers rounding on `(taxable_cents * rate_bp) / 10000`, and `Order.total_cents = subtotal_cents - discount_cents + tax_cents`.

## Interface Contract

- `shoplite/tax.py`:
  - `TaxService()` with `set_rate(region: str, rate_bp: int) -> None` and `calculate_tax_cents(lines: list[OrderLine], products: dict[str, Product], region: str, discount_cents: int = 0) -> int`.
- `shoplite/app.py`:
  - `App` gains attribute `tax: TaxService` wired in `build_app`.
- `shoplite/orders.py`:
  - `OrderService.checkout(cart_id: str, region: str | None = None, discount_cents: int = 0) -> Order`

## Files to Inspect / Modify

- `shoplite/app.py`
- `shoplite/orders.py`
- `shoplite/tax.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
