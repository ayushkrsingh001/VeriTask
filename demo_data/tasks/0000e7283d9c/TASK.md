# Fix cart quantity merging when adding the same product twice

- **Task ID:** `0000e7283d9c`
- **Template:** `bugfix_family`
- **Type:** `bugfix`
- **Category:** `cart`
- **Difficulty:** `easy` (score: 1.94)

## Requirements

- **REQ-1**: Resolve the reported defect: Adding the same product to a cart twice does not accumulate its quantity.
- **REQ-2**: Preserve all existing ShopLite public interfaces and behaviors without regressions.

## Interface Contract

- Affected API: `CartService.add_item(self, cart_id: str, product_id: str, quantity: int) -> Cart` in `shoplite/cart.py`
- Do not break any existing passing tests in `tests/`.

## Files to Inspect / Modify

- `shoplite/cart.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
