"""Hidden tests for discount_codes feature."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from shoplite import App, OutOfStock, Product
from shoplite.errors import InvalidDiscount


def _add_custom_product(app: App, pid: str, price_cents: int, stock: int = 20) -> None:
    app.repo.add_product(
        Product(id=pid, name=f"Prod {pid}", price_cents=price_cents, stock=stock, category="books")
    )

@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-3")
def test_discount_happy_path_public(app: App) -> None:
    price = 5000
    _add_custom_product(app, "p-disc", price)
    app.discounts.create_code("SAVE", "percent", 20)
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-disc", 1)
    order = app.orders.checkout(cart.id, discount_code="SAVE")
    expected_discount = (price * 20) // 100
    assert order.discount_cents == expected_discount
    assert order.tax_cents == 0
    assert order.total_cents == price - expected_discount

@pytest.mark.req("REQ-2")
def test_checkout_without_discount_code_unchanged_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    order = seeded_app.orders.checkout(cart.id)
    assert order.subtotal_cents == 5000
    assert order.discount_cents == 0
    assert order.tax_cents == 0
    assert order.total_cents == 5000

@pytest.mark.req("REQ-5")
def test_unknown_discount_code_raises_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        seeded_app.orders.checkout(cart.id, discount_code="DOES_NOT_EXIST")
    assert exc_info.value.reason == "unknown"
