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

@pytest.mark.req("REQ-4")
def test_wishlist_duplicate_policy_public(seeded_app: App) -> None:
    seeded_app.wishlist.add("u1", "p-book-1")
    with pytest.raises(WishlistError) as exc_info:
        seeded_app.wishlist.add("u1", "p-book-1")
    assert exc_info.value.reason == "duplicate"
