# Add product search and filtering to repository

- **Task ID:** `bf68a9d0ce04`
- **Template:** `product_search_filter`
- **Type:** `feature`
- **Category:** `catalog`
- **Difficulty:** `easy` (score: 4.84)

## Requirements

- **REQ-1**: `InMemoryRepo.search_products(query="", category=None, min_price=None, max_price=None)` returns matching `Product` objects preserving insertion order.
- **REQ-2**: Name matching uses `substring` matching (query appears anywhere in product name) and is case-insensitive.
- **REQ-3**: An empty or whitespace-only `query` matches all products (subject to category/price filters).
- **REQ-4**: When `category` is provided, only products with `product.category == category` are returned.
- **REQ-5**: Price bounds (`min_price`, `max_price`) use strictly exclusive (`>`, `<`) comparisons.
- **REQ-6**: Combining `query`, `category`, and price bounds applies all active filters together (logical AND).

## Interface Contract

- `shoplite/repository.py`:
  - `InMemoryRepo.search_products(query: str = "", category: str | None = None, min_price: int | None = None, max_price: int | None = None) -> list[Product]`

## Files to Inspect / Modify

- `shoplite/repository.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
