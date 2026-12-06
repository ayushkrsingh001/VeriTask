"""Hidden tests for tax_calculation feature."""

from __future__ import annotations

import pytest

from shoplite import App, NotFound, OrderLine, Product


def _expected_tax(taxable: int, rate_bp: int) -> int:
    num = taxable * rate_bp
    q, r = divmod(num, 10000)
    if r > 5000 or (r == 5000 and q % 2 == 1):
        q += 1
    return q

@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-2")
def test_default_us_region_tax_at_checkout_public(app: App) -> None:
    app.repo.add_product(Product(id="p-toy", name="Toy", price_cents=2000, stock=5, category="toys"))
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-toy", 1)
    order = app.orders.checkout(cart.id, region="US")
    expected = _expected_tax(2000, 1250)
    assert order.tax_cents == expected
    assert order.total_cents == 2000 + expected

@pytest.mark.req("REQ-2")
def test_no_region_keeps_zero_tax_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-toy-1", 1)
    order = seeded_app.orders.checkout(cart.id, region=None)
    assert order.tax_cents == 0
    assert order.total_cents == 1500
