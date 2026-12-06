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


@pytest.mark.req("REQ-2")
def test_cancel_unknown_order_raises_not_found(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.orders.cancel("order-unknown")


@pytest.mark.req("REQ-3")
def test_cancel_restock_policy_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 3)   # initial 10 -> 7
    seeded_app.cart.add_item(cart.id, "p-food-1", 4)   # initial 15 -> 11
    order = seeded_app.orders.checkout(cart.id)

    seeded_app.orders.cancel(order.id)
    assert seeded_app.inventory.available("p-book-1") == 10
    assert seeded_app.inventory.available("p-food-1") == 15


@pytest.mark.req("REQ-4")
def test_cancel_window_exact_and_expired_boundary(seeded_app: App) -> None:
    c1 = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(c1.id, "p-book-1", 1)
    o_ok = seeded_app.orders.checkout(c1.id)

    c2 = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(c2.id, "p-toy-1", 1)
    o_late = seeded_app.orders.checkout(c2.id)

    # Exactly at window boundary still succeeds
    seeded_app.clock.advance(minutes=1440)
    assert seeded_app.orders.cancel(o_ok.id).status == "CANCELLED"
    assert seeded_app.inventory.available("p-book-1") == 10

    # 1 minute past boundary fails
    seeded_app.clock.advance(minutes=1)
    with pytest.raises(CancellationError) as exc_info:
        seeded_app.orders.cancel(o_late.id)
    assert exc_info.value.reason == "expired_window"
    assert seeded_app.orders.get(o_late.id).status == "PLACED"
    assert seeded_app.inventory.available("p-toy-1") == 7


@pytest.mark.req("REQ-5")
def test_double_cancel_behavior(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-2", 2)  # stock 5 -> 3
    order = seeded_app.orders.checkout(cart.id)

    seeded_app.orders.cancel(order.id)
    assert seeded_app.inventory.available("p-book-2") == 5

    second = seeded_app.orders.cancel(order.id)
    assert second.status == "CANCELLED"
    assert seeded_app.inventory.available("p-book-2") == 5


@pytest.mark.req("REQ-6")
def test_cancel_isolated_from_other_orders(seeded_app: App) -> None:
    c1 = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(c1.id, "p-book-1", 1)
    o1 = seeded_app.orders.checkout(c1.id)

    c2 = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(c2.id, "p-book-1", 1)
    o2 = seeded_app.orders.checkout(c2.id)

    seeded_app.orders.cancel(o1.id)
    assert seeded_app.orders.get(o1.id).status == "CANCELLED"
    assert seeded_app.orders.get(o2.id).status == "PLACED"
    assert seeded_app.inventory.available("p-book-1") == 9
