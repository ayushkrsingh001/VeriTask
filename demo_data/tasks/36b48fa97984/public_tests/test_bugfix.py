"""Regression tests for bugfix: checkout_partial_reserve."""

from __future__ import annotations

import pytest

from shoplite import App, OutOfStock

@pytest.mark.req("REQ-1")
def test_failed_checkout_rolls_back_earlier_stock_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 4)
    seeded_app.cart.add_item(cart.id, "p-toy-2", 5)  # exceeds stock 2
    with pytest.raises(OutOfStock):
        seeded_app.orders.checkout(cart.id)
    assert seeded_app.inventory.available("p-book-1") == 10
