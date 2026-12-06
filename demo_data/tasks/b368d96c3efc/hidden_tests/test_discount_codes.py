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


@pytest.mark.req("REQ-3")
def test_percent_rounding_edge_case(app: App) -> None:
    # Choose a price >= min_subtotal where (price * value_percent) % 100 >= 50
    edge_map = {5: 5010, 10: 5005, 15: 5010, 20: 5003, 25: 5002}
    price = edge_map[20]
    _add_custom_product(app, "p-edge", price)
    app.discounts.create_code("ROUND", "percent", 20)
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-edge", 1)
    order = app.orders.checkout(cart.id, discount_code="ROUND")
    expected = (price * 20) // 100
    assert order.discount_cents == expected
    assert order.total_cents == price - expected


@pytest.mark.req("REQ-4")
def test_discount_case_sensitivity(app: App) -> None:
    price = 3000
    _add_custom_product(app, "p-case", price)
    app.discounts.create_code("SpringSale", "percent", 20)
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-case", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        app.orders.checkout(cart.id, discount_code="springsale")
    assert exc_info.value.reason == "unknown"
    order = app.orders.checkout(cart.id, discount_code="SpringSale")
    assert order.discount_cents > 0


@pytest.mark.req("REQ-5")
def test_unknown_discount_code_raises_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        seeded_app.orders.checkout(cart.id, discount_code="DOES_NOT_EXIST")
    assert exc_info.value.reason == "unknown"


@pytest.mark.req("REQ-6")
def test_discount_never_exceeds_subtotal(app: App) -> None:
    price = 400
    _add_custom_product(app, "p-cap", price)
    app.discounts.create_code("HUGE", "fixed", price + 1000)
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-cap", 1)
    order = app.orders.checkout(cart.id, discount_code="HUGE")
    assert order.discount_cents == price
    assert order.total_cents == 0


@pytest.mark.req("REQ-7")
def test_checkout_atomicity_on_out_of_stock(app: App) -> None:
    _add_custom_product(app, "p-ok", 2500, stock=5)
    _add_custom_product(app, "p-low", 1000, stock=1)
    app.discounts.create_code("ATOMIC", "percent", 20, max_uses=2)

    bad_cart = app.cart.create_cart()
    app.cart.add_item(bad_cart.id, "p-ok", 2)
    app.cart.add_item(bad_cart.id, "p-low", 3)
    with pytest.raises(OutOfStock):
        app.orders.checkout(bad_cart.id, discount_code="ATOMIC")

    # Stock untouched and both discount uses still available
    assert app.inventory.available("p-ok") == 5
    good_cart = app.cart.create_cart()
    app.cart.add_item(good_cart.id, "p-ok", 1)
    order1 = app.orders.checkout(good_cart.id, discount_code="ATOMIC")
    assert order1.discount_cents > 0
    order2 = app.orders.checkout(good_cart.id, discount_code="ATOMIC")
    assert order2.discount_cents > 0

    # max_uses=2 is now exhausted
    exhausted_cart = app.cart.create_cart()
    app.cart.add_item(exhausted_cart.id, "p-ok", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        app.orders.checkout(exhausted_cart.id, discount_code="ATOMIC")
    assert exc_info.value.reason == "exhausted"


@pytest.mark.req("REQ-1")
def test_explicit_min_subtotal_boundary(app: App) -> None:
    _add_custom_product(app, "p-below", 1999)
    _add_custom_product(app, "p-exact", 2000)
    app.discounts.create_code("MINCODE", "percent", 20, min_subtotal_cents=2000)

    cart_below = app.cart.create_cart()
    app.cart.add_item(cart_below.id, "p-below", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        app.orders.checkout(cart_below.id, discount_code="MINCODE")
    assert exc_info.value.reason == "min_subtotal"

    cart_exact = app.cart.create_cart()
    app.cart.add_item(cart_exact.id, "p-exact", 1)
    order = app.orders.checkout(cart_exact.id, discount_code="MINCODE")
    assert order.discount_cents > 0


@pytest.mark.req("REQ-9")
def test_max_uses_boundary_and_failed_checkout(app: App) -> None:
    price = 3000
    _add_custom_product(app, "p-use", price, stock=50)
    app.discounts.create_code("LIMITED", "percent", 20)

    for _ in range(3):
        c = app.cart.create_cart()
        app.cart.add_item(c.id, "p-use", 1)
        order = app.orders.checkout(c.id, discount_code="LIMITED")
        assert order.discount_cents > 0

    c_over = app.cart.create_cart()
    app.cart.add_item(c_over.id, "p-use", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        app.orders.checkout(c_over.id, discount_code="LIMITED")
    assert exc_info.value.reason == "exhausted"


@pytest.mark.req("REQ-10")
def test_expiry_boundary_with_clock(app: App) -> None:
    price = 3000
    _add_custom_product(app, "p-exp", price, stock=20)
    expires_at = app.clock.now() + timedelta(hours=2)
    app.discounts.create_code("FLASH", "percent", 20, expires_at=expires_at)

    c1 = app.cart.create_cart()
    app.cart.add_item(c1.id, "p-exp", 1)
    order = app.orders.checkout(c1.id, discount_code="FLASH")
    assert order.discount_cents > 0

    app.clock.advance(hours=2)
    c2 = app.cart.create_cart()
    app.cart.add_item(c2.id, "p-exp", 1)
    with pytest.raises(InvalidDiscount) as exc_info:
        app.orders.checkout(c2.id, discount_code="FLASH")
    assert exc_info.value.reason == "expired"
