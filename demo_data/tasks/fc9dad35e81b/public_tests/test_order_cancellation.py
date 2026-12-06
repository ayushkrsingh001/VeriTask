"""Hidden tests for order_cancellation feature."""

from __future__ import annotations

import pytest

from shoplite import App, NotFound
from shoplite.errors import CancellationError

@pytest.mark.req("REQ-1")
def test_cancel_order_sets_cancelled_status_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    order = seeded_app.orders.checkout(cart.id)

    cancelled = seeded_app.orders.cancel(order.id)
    assert cancelled.status == "CANCELLED"
    assert seeded_app.orders.get(order.id).status == "CANCELLED"

@pytest.mark.req("REQ-3")
def test_cancel_restock_policy_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 3)   # initial 10 -> 7
    seeded_app.cart.add_item(cart.id, "p-food-1", 4)   # initial 15 -> 11
    order = seeded_app.orders.checkout(cart.id)

    seeded_app.orders.cancel(order.id)
    assert seeded_app.inventory.available("p-book-1") == 10
    assert seeded_app.inventory.available("p-food-1") == 15
