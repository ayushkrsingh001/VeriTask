# Fix checkout leaving stock partially reserved on failure

- **Task ID:** `36b48fa97984`
- **Template:** `bugfix_family`
- **Type:** `bugfix`
- **Category:** `orders`
- **Difficulty:** `easy` (score: 2.26)

## Requirements

- **REQ-1**: Resolve the reported defect: Failed checkout still leaves stock reserved for earlier items in the cart.
- **REQ-2**: Preserve all existing ShopLite public interfaces and behaviors without regressions.

## Interface Contract

- Affected API: `OrderService.checkout(self, cart_id: str) -> Order` in `shoplite/orders.py`
- Do not break any existing passing tests in `tests/`.

## Files to Inspect / Modify

- `shoplite/orders.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
