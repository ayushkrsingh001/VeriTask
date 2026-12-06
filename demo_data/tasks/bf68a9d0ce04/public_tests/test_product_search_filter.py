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
