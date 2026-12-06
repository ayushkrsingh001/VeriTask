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


@pytest.mark.req("REQ-1")
def test_failed_checkout_rolls_back_multiple_prior_lines(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    seeded_app.cart.add_item(cart.id, "p-food-1", 3)
    seeded_app.cart.add_item(cart.id, "p-toy-2", 9)
    with pytest.raises(OutOfStock):
        seeded_app.orders.checkout(cart.id)
    assert seeded_app.inventory.available("p-book-1") == 10
    assert seeded_app.inventory.available("p-food-1") == 15


@pytest.mark.req("REQ-2")
def test_subsequent_valid_checkout_succeeds_after_rollback(seeded_app: App) -> None:
    bad_cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(bad_cart.id, "p-book-1", 9)
    seeded_app.cart.add_item(bad_cart.id, "p-toy-2", 5)
    with pytest.raises(OutOfStock):
        seeded_app.orders.checkout(bad_cart.id)

    good_cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(good_cart.id, "p-book-1", 9)
    order = seeded_app.orders.checkout(good_cart.id)
    assert order.status == "PLACED"
    assert seeded_app.inventory.available("p-book-1") == 1
