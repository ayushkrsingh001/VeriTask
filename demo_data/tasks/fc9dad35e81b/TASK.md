# Add order cancellation with restocking policy

- **Task ID:** `fc9dad35e81b`
- **Template:** `order_cancellation`
- **Type:** `feature`
- **Category:** `orders`
- **Difficulty:** `medium` (score: 7.22)

## Requirements

- **REQ-1**: `OrderService.cancel(order_id)` cancels an existing order, setting `order.status = "CANCELLED"` and returning the updated `Order`.
- **REQ-2**: Cancelling a non-existent `order_id` raises `NotFound`.
- **REQ-3**: All order lines have their reserved quantities restocked into inventory via `InventoryService.release`.- REQ-4: Cancellation is only permitted within 1440 minute(s) of `order.created_at` (using the injected `Clock`); attempting to cancel strictly after the window raises `CancellationError("expired_window")` without changing stock or status.
- **REQ-5**: Cancelling an already-cancelled order is idempotent: it returns the cancelled `Order` without restocking inventory a second time.
- **REQ-6**: Cancelling one order never alters the status of other placed orders.

## Interface Contract

- `shoplite/errors.py`:
  - `CancellationError(ShopError)` — `__init__(self, reason: str)` storing `self.reason` in `{"expired_window", "already_cancelled"}`.
- `shoplite/orders.py`:
  - `OrderService.cancel(order_id: str) -> Order`

## Files to Inspect / Modify

- `shoplite/errors.py`
- `shoplite/orders.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
