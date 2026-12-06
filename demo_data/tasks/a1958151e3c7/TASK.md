# Add per-user wishlist management

- **Task ID:** `a1958151e3c7`
- **Template:** `wishlist`
- **Type:** `feature`
- **Category:** `catalog`
- **Difficulty:** `hard` (score: 9.42)

## Requirements

- **REQ-1**: `WishlistService` (exposed as `app.wishlist`) manages per-user wishlists via `add(user_id, product_id)`, `remove(user_id, product_id)`, `list(user_id)`, and `move_to_cart(user_id, product_id, cart_id, quantity=1)`.
- **REQ-2**: Adding an unknown `product_id` raises `NotFound`.
- **REQ-3**: Each user wishlist may hold at most 5 items; adding another distinct product raises `WishlistError("full")`.
- **REQ-4**: Adding a product already in the user's wishlist raises `WishlistError("duplicate")`.
- **REQ-5**: `remove(user_id, product_id)` removes the item from the wishlist or raises `NotFound` if absent.
- **REQ-6**: `move_to_cart(user_id, product_id, cart_id, quantity=1)` checks that the item is in the wishlist (`NotFound` if absent), verifies sufficient stock (`OutOfStock` if insufficient, leaving wishlist unchanged), adds the item to the cart, and keeps it on the wishlist.

## Interface Contract

- `shoplite/errors.py`:
  - `WishlistError(ShopError)` — `__init__(self, reason: str)` storing `self.reason` in `{"full", "duplicate"}`.
- `shoplite/wishlist.py`:
  - `WishlistService(repo, cart_service)` with `add`, `remove`, `list`, `move_to_cart`.
- `shoplite/app.py`:
  - `App` gains attribute `wishlist: WishlistService` wired in `build_app`.

## Files to Inspect / Modify

- `shoplite/app.py`
- `shoplite/errors.py`
- `shoplite/repository.py`
- `shoplite/wishlist.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
