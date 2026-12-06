# Add low-stock alert notifications on inventory reserve

- **Task ID:** `0085156a4a1c`
- **Template:** `low_stock_alerts`
- **Type:** `feature`
- **Category:** `inventory`
- **Difficulty:** `medium` (score: 6.96)

## Requirements

- **REQ-1**: `InventoryService.register_alert_handler(callback)` registers a callable invoked as `callback(product_id, remaining_stock)` when a reservation causes low stock.
- **REQ-2**: Low stock is triggered after `reserve(product_id, quantity)` when remaining stock is `<= 1` (including `0` remaining stock).
- **REQ-3**: Above the threshold (`stock > 1`), `reserve` does NOT trigger any alert.
- **REQ-4**: Alert frequency is `once`: an alert fires only once per product while stock stays at or below 1, resetting only if `release` raises stock back above 1.
- **REQ-5**: `InventoryService.release(product_id, quantity)` never triggers low-stock alerts.
- **REQ-6**: Multiple registered handlers are all notified in registration order.

## Interface Contract

- `shoplite/inventory.py`:
  - `InventoryService.register_alert_handler(callback: Callable[[str, int], None]) -> None`

## Files to Inspect / Modify

- `shoplite/inventory.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
