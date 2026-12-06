"""Hidden tests for wishlist feature."""

from __future__ import annotations

import pytest

from shoplite import App, InvalidQuantity, NotFound, OutOfStock, Product
from shoplite.errors import WishlistError


@pytest.mark.req("REQ-1")
def test_wishlist_add_list_and_per_user_isolation_public(seeded_app: App) -> None:
    seeded_app.wishlist.add("u1", "p-book-1")
    seeded_app.wishlist.add("u1", "p-toy-1")
    seeded_app.wishlist.add("u2", "p-food-1")
    assert [p.id for p in seeded_app.wishlist.list("u1")] == ["p-book-1", "p-toy-1"]
    assert [p.id for p in seeded_app.wishlist.list("u2")] == ["p-food-1"]
    assert seeded_app.wishlist.list("u3") == []


@pytest.mark.req("REQ-2")
def test_wishlist_add_unknown_product_raises(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.wishlist.add("u1", "p-nonexistent")


@pytest.mark.req("REQ-3")
def test_wishlist_max_items_boundary(app: App) -> None:
    for idx in range(6):
        app.repo.add_product(
            Product(id=f"pw-{idx}", name=f"W {idx}", price_cents=100, stock=5, category="books")
        )
    for idx in range(5):
        res = app.wishlist.add("u1", f"pw-{idx}")
        assert len(res) == idx + 1
    with pytest.raises(WishlistError) as exc_info:
        app.wishlist.add("u1", "pw-5")
    assert exc_info.value.reason == "full"


@pytest.mark.req("REQ-4")
def test_wishlist_duplicate_policy_public(seeded_app: App) -> None:
    seeded_app.wishlist.add("u1", "p-book-1")
    with pytest.raises(WishlistError) as exc_info:
        seeded_app.wishlist.add("u1", "p-book-1")
    assert exc_info.value.reason == "duplicate"


@pytest.mark.req("REQ-5")
def test_wishlist_remove_and_missing(seeded_app: App) -> None:
    seeded_app.wishlist.add("u1", "p-book-1")
    seeded_app.wishlist.add("u1", "p-toy-1")
    remaining = seeded_app.wishlist.remove("u1", "p-book-1")
    assert remaining == ["p-toy-1"]
    with pytest.raises(NotFound):
        seeded_app.wishlist.remove("u1", "p-book-1")


@pytest.mark.req("REQ-6")
def test_wishlist_move_to_cart_policy_and_stock_check(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.wishlist.add("u1", "p-toy-2")  # stock = 2

    with pytest.raises(NotFound):
        seeded_app.wishlist.move_to_cart("u1", "p-book-1", cart.id)
    with pytest.raises(InvalidQuantity):
        seeded_app.wishlist.move_to_cart("u1", "p-toy-2", cart.id, quantity=0)
    with pytest.raises(OutOfStock):
        seeded_app.wishlist.move_to_cart("u1", "p-toy-2", cart.id, quantity=5)
    assert [p.id for p in seeded_app.wishlist.list("u1")] == ["p-toy-2"]

    seeded_app.wishlist.move_to_cart("u1", "p-toy-2", cart.id, quantity=2)
    assert len(cart.items) == 1 and cart.items[0].quantity == 2
    assert [p.id for p in seeded_app.wishlist.list("u1")] == ["p-toy-2"]
