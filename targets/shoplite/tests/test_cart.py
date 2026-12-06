"""Tests for CartService and InMemoryRepo cart operations."""

from __future__ import annotations

import pytest

from shoplite import App, InvalidQuantity, NotFound


def test_create_cart_assigns_deterministic_ids(app: App) -> None:
    c1 = app.cart.create_cart()
    c2 = app.cart.create_cart()
    assert c1.id == "cart-1"
    assert c2.id == "cart-2"
    assert c1.items == []


def test_add_item_single_product(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    updated = seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    assert len(updated.items) == 1
    assert updated.items[0].product_id == "p-book-1"
    assert updated.items[0].quantity == 2


def test_add_item_merges_same_product(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    updated = seeded_app.cart.add_item(cart.id, "p-book-1", 3)
    assert len(updated.items) == 1
    assert updated.items[0].quantity == 5


def test_add_item_distinct_products(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 1)
    seeded_app.cart.add_item(cart.id, "p-toy-1", 4)
    assert len(cart.items) == 2


def test_add_item_zero_quantity_raises(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    with pytest.raises(InvalidQuantity):
        seeded_app.cart.add_item(cart.id, "p-book-1", 0)


def test_add_item_negative_quantity_raises(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    with pytest.raises(InvalidQuantity):
        seeded_app.cart.add_item(cart.id, "p-book-1", -3)


def test_add_item_unknown_product_raises(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    with pytest.raises(NotFound):
        seeded_app.cart.add_item(cart.id, "missing-prod", 1)


def test_add_item_unknown_cart_raises(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.cart.add_item("cart-999", "p-book-1", 1)


def test_remove_item_removes_exact_product(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 1)
    seeded_app.cart.add_item(cart.id, "p-toy-1", 2)
    seeded_app.cart.remove_item(cart.id, "p-toy-1")
    assert [i.product_id for i in cart.items] == ["p-book-1"]


def test_remove_item_absent_raises(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    with pytest.raises(NotFound):
        seeded_app.cart.remove_item(cart.id, "p-book-1")


def test_cart_subtotal_cents_multi_item(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)  # 2 * 2500 = 5000
    seeded_app.cart.add_item(cart.id, "p-food-1", 3)  # 3 * 1200 = 3600
    assert seeded_app.cart.subtotal_cents(cart.id) == 8600


def test_cart_subtotal_empty_is_zero(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    assert seeded_app.cart.subtotal_cents(cart.id) == 0


def test_list_products_preserves_insertion_order(seeded_app: App) -> None:
    ids = [p.id for p in seeded_app.repo.list_products()]
    assert ids == ["p-book-1", "p-book-2", "p-toy-1", "p-toy-2", "p-food-1"]
