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


@pytest.mark.req("REQ-2")
def test_page_size_clamped_to_max(app: App) -> None:
    _seed_many(app, 3)
    res = app.repo.list_products_page(page=1, page_size=75)
    assert res.page_size == 50
    assert res.total == 3
    res_exact = app.repo.list_products_page(page=1, page_size=50)
    assert res_exact.page_size == 50


@pytest.mark.req("REQ-3")
def test_sort_by_all_fields_asc_and_desc_public(seeded_app: App) -> None:
    by_price_desc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="price", order="desc")
    assert [p.id for p in by_price_desc.items] == ["p-toy-2", "p-book-2", "p-book-1", "p-toy-1", "p-food-1"]

    by_name_asc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="name", order="asc")
    assert by_name_asc.items[0].name == "Artisan Honey"

    by_stock_asc = seeded_app.repo.list_products_page(page=1, page_size=10, sort_by="stock", order="asc")
    assert by_stock_asc.items[0].id == "p-toy-2"


@pytest.mark.req("REQ-4")
def test_tie_breaker_ordering(app: App) -> None:
    app.repo.add_product(Product(id="p-b", name="Alpha", price_cents=500, stock=5, category="books"))
    app.repo.add_product(Product(id="p-a", name="Zulu", price_cents=500, stock=5, category="books"))
    res_asc = app.repo.list_products_page(page=1, page_size=10, sort_by="price", order="asc")
    res_desc = app.repo.list_products_page(page=1, page_size=10, sort_by="price", order="desc")
    assert [p.id for p in res_asc.items] == ["p-a", "p-b"]
    assert [p.id for p in res_desc.items] == ["p-a", "p-b"]


@pytest.mark.req("REQ-5")
def test_out_of_range_and_empty_catalog(app: App) -> None:
    empty_res = app.repo.list_products_page()
    assert empty_res.items == []
    assert empty_res.total == 0
    assert empty_res.total_pages == 0

    _seed_many(app, 1)
    single_res = app.repo.list_products_page(page=1, page_size=1)
    assert len(single_res.items) == 1
    assert single_res.total_pages == 1

    _seed_many(app, 3)
    res = app.repo.list_products_page(page=99, page_size=2)
    assert res.items == []
    assert res.total == 3
    assert res.total_pages == 2


@pytest.mark.req("REQ-6")
def test_invalid_pagination_inputs_raise(seeded_app: App) -> None:
    with pytest.raises(InvalidPagination):
        seeded_app.repo.list_products_page(page=0)
    with pytest.raises(InvalidPagination):
        seeded_app.repo.list_products_page(page_size=0)
    with pytest.raises(InvalidPagination):
        seeded_app.repo.list_products_page(sort_by="invalid_field")
    with pytest.raises(InvalidPagination):
        seeded_app.repo.list_products_page(order="sideways")
