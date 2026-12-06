"""Tests for OrderService checkout and retrieval."""

from __future__ import annotations

from datetime import datetime

import pytest

from shoplite import App, EmptyCart, NotFound, OutOfStock


def test_checkout_creates_placed_order(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)  # 5000
    seeded_app.cart.add_item(cart.id, "p-toy-1", 1)   # 1500
    order = seeded_app.orders.checkout(cart.id)

    assert order.id == "order-1"
    assert order.cart_id == cart.id
    assert order.status == "PLACED"
    assert order.subtotal_cents == 6500
    assert order.discount_cents == 0
    assert order.tax_cents == 0
    assert order.total_cents == 6500
    assert order.created_at == datetime(2025, 1, 1, 0, 0, 0)
    assert len(order.lines) == 2


def test_checkout_reserves_inventory(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 3)
    seeded_app.orders.checkout(cart.id)
    assert seeded_app.inventory.available("p-book-1") == 7


def test_checkout_empty_cart_raises(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    with pytest.raises(EmptyCart):
        seeded_app.orders.checkout(cart.id)


def test_checkout_unknown_cart_raises(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.orders.checkout("cart-missing")


def test_checkout_out_of_stock_is_atomic(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)  # available 10
    seeded_app.cart.add_item(cart.id, "p-toy-2", 5)   # available 2 -> fails
    with pytest.raises(OutOfStock):
        seeded_app.orders.checkout(cart.id)
    assert seeded_app.inventory.available("p-book-1") == 10
    assert seeded_app.inventory.available("p-toy-2") == 2


def test_get_order_returns_saved_order(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-food-1", 2)
    created = seeded_app.orders.checkout(cart.id)
    fetched = seeded_app.orders.get(created.id)
    assert fetched == created


def test_get_unknown_order_raises(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.orders.get("order-999")


def test_checkout_uses_injected_clock(seeded_app: App) -> None:
    seeded_app.clock.advance(hours=3)
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-food-1", 1)
    order = seeded_app.orders.checkout(cart.id)
    assert order.created_at == datetime(2025, 1, 1, 3, 0, 0)
