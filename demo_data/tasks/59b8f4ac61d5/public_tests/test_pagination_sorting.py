"""Hidden tests for pagination_sorting feature."""

from __future__ import annotations

import pytest

from shoplite import App, Product
from shoplite.errors import InvalidPagination


def _seed_many(app: App, count: int) -> None:
    for idx in range(1, count + 1):
        app.repo.add_product(
            Product(
                id=f"p-{idx:03d}",
                name=f"Item {count - idx:03d}",
                price_cents=100 * idx,
                stock=idx * 2,
                category="books",
            )
        )

@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-2")
def test_default_pagination_and_metadata_public(app: App) -> None:
    _seed_many(app, 22)
    res = app.repo.list_products_page()
    assert res.page == 1
    assert res.page_size == 20
    assert res.total == 22
    assert res.total_pages == 2
    assert len(res.items) == 20

    res2 = app.repo.list_products_page(page=2)
    assert len(res2.items) == 2

@pytest.mark.req("REQ-3")
def test_sort_by_all_fields_asc_and_desc_public(seeded_app: App) -> None:
    by_price_desc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="price", order="desc")
    assert [p.id for p in by_price_desc.items] == ["p-toy-2", "p-book-2", "p-book-1", "p-toy-1", "p-food-1"]

    by_name_asc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="name", order="asc")
    assert by_name_asc.items[0].name == "Artisan Honey"

    by_stock_asc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="stock", order="asc")
    assert by_stock_asc.items[0].id == "p-toy-2"
