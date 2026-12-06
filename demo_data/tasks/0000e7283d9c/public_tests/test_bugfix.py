"""Regression tests for bugfix: merge_qty_overwrite."""

from __future__ import annotations

import pytest

from shoplite import App, OutOfStock

@pytest.mark.req("REQ-1")
def test_add_same_product_accumulates_quantity_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    seeded_app.cart.add_item(cart.id, "p-book-1", 3)
    assert cart.items[0].quantity == 5
