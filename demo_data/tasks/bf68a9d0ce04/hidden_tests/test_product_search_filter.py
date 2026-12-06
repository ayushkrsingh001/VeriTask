"""Hidden tests for product_search_filter feature."""

from __future__ import annotations

import pytest

from shoplite import App


@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-3")
def test_empty_query_returns_all_in_insertion_order_public(seeded_app: App) -> None:
    res = seeded_app.repo.search_products(query="   ")
    assert [p.id for p in res] == ["p-book-1", "p-book-2", "p-toy-1", "p-toy-2", "p-food-1"]


@pytest.mark.req("REQ-2")
def test_match_mode_semantics_public(seeded_app: App) -> None:
    # "Clean Code" has prefix "Clean", token "Code", substring "ean"
    res_prefix = seeded_app.repo.search_products(query="Clean")
    assert [p.id for p in res_prefix] == ["p-book-1"]

    res_token = seeded_app.repo.search_products(query="Code")
    assert [p.id for p in res_token] == ["p-book-1"]

    res_sub = seeded_app.repo.search_products(query="ean")
    assert [p.id for p in res_sub] == ["p-book-1"]


@pytest.mark.req("REQ-2")
def test_case_sensitivity_matching(seeded_app: App) -> None:
    res = seeded_app.repo.search_products(query="clean")
    assert [p.id for p in res] == ["p-book-1"]


@pytest.mark.req("REQ-4")
def test_category_filter(seeded_app: App) -> None:
    books = seeded_app.repo.search_products(category="books")
    assert [p.id for p in books] == ["p-book-1", "p-book-2"]
    none_cat = seeded_app.repo.search_products(category="electronics")
    assert none_cat == []


@pytest.mark.req("REQ-5")
def test_price_boundary_inclusivity(seeded_app: App) -> None:
    # Prices: p-food-1=1200, p-toy-1=1500, p-book-1=2500, p-book-2=4000, p-toy-2=6000
    res = seeded_app.repo.search_products(min_price=1500, max_price=4000)
    assert [p.id for p in res] == ["p-book-1"]


@pytest.mark.req("REQ-6")
def test_combined_filters(seeded_app: App) -> None:
    res = seeded_app.repo.search_products(query="Blocks", category="toys", min_price=1000, max_price=2000)
    assert [p.id for p in res] == ["p-toy-1"]
