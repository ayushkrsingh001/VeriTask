# Add paginated and sorted product listing

- **Task ID:** `59b8f4ac61d5`
- **Template:** `pagination_sorting`
- **Type:** `feature`
- **Category:** `catalog`
- **Difficulty:** `medium` (score: 6.26)

## Requirements

- **REQ-1**: `InMemoryRepo.list_products_page(page=1, page_size=None, sort_by="stock", order="asc")` returns a `PageResult(items, total, page, page_size, total_pages)`.
- **REQ-2**: When `page_size` is `None`, it defaults to 20; any `page_size` greater than 50 is clamped to 50.
- **REQ-3**: `sort_by` supports `"price"`, `"name"`, and `"stock"` (default `"stock"`), and `order` supports `"asc"` and `"desc"`.
- **REQ-4**: Ties on the primary sort field are broken deterministically in ascending order by product `id`.
- **REQ-5**: Out-of-range pages (`page > total_pages`) return an empty `items` list while preserving `total` and `total_pages`.
- **REQ-6**: Invalid arguments (`page < 1`, `page_size < 1`, unknown `sort_by`, or unknown `order`) raise `InvalidPagination`.

## Interface Contract

- `shoplite/errors.py`:
  - `InvalidPagination(ShopError)`
- `shoplite/repository.py`:
  - `PageResult` dataclass with attributes `items: list[Product]`, `total: int`, `page: int`, `page_size: int`, `total_pages: int`.
  - `InMemoryRepo.list_products_page(page: int = 1, page_size: int | None = None, sort_by: str = "stock", order: str = "asc") -> PageResult`

## Files to Inspect / Modify

- `shoplite/errors.py`
- `shoplite/repository.py`

## Example Tests

Sample tests are provided in `public_tests/` to illustrate expected behavior.
Your solution must pass the complete hidden test suite as well as all existing repository tests.
