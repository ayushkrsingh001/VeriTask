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


@pytest.mark.req("REQ-1")
def test_custom_region_rate_registration(app: App) -> None:
    app.tax.set_rate("EU", 2000)
    app.repo.add_product(Product(id="p-toy", name="Toy", price_cents=1000, stock=5, category="toys"))
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-toy", 1)
    order = app.orders.checkout(cart.id, region="EU")
    assert order.tax_cents == 200
    assert order.total_cents == 1200


@pytest.mark.req("REQ-2")
def test_no_region_keeps_zero_tax_public(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-toy-1", 1)
    order = seeded_app.orders.checkout(cart.id, region=None)
    assert order.tax_cents == 0
    assert order.total_cents == 1500


@pytest.mark.req("REQ-3")
def test_unknown_region_raises_not_found(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-toy-1", 1)
    with pytest.raises(NotFound):
        seeded_app.orders.checkout(cart.id, region="ZZ-UNKNOWN")


@pytest.mark.req("REQ-4")
def test_exempt_category_handling(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 1)  # 2500 books
    seeded_app.cart.add_item(cart.id, "p-food-1", 1)  # 1200 food
    seeded_app.cart.add_item(cart.id, "p-toy-1", 1)   # 1500 toys
    order = seeded_app.orders.checkout(cart.id, region="US")
    taxable = 1200 + 1500
    expected = _expected_tax(taxable, 1250)
    assert order.tax_cents == expected


@pytest.mark.req("REQ-5")
@pytest.mark.req("REQ-6")
def test_tax_on_policy_and_total_equation(app: App) -> None:
    app.repo.add_product(Product(id="p-t", name="T", price_cents=4000, stock=5, category="toys"))
    cart = app.cart.create_cart()
    app.cart.add_item(cart.id, "p-t", 1)
    order = app.orders.checkout(cart.id, region="US", discount_cents=1000)
    expected = _expected_tax(3000, 1250)
    assert order.discount_cents == 1000
    assert order.tax_cents == expected
    assert order.total_cents == 4000 - 1000 + expected


@pytest.mark.req("REQ-6")
def test_tax_rounding_half_cent_boundaries(app: App) -> None:
    # Use 500 bp (5%) on custom region so exact 0.5 and 1.5 cent cases are deterministic
    app.tax.set_rate("EDGE", 500)
    p_even = Product(id="p-even", name="Even", price_cents=10, stock=5, category="toys")
    p_odd = Product(id="p-odd", name="Odd", price_cents=30, stock=5, category="toys")
    products = {"p-even": p_even, "p-odd": p_odd}
    t_even = app.tax.calculate_tax_cents(
        [OrderLine(product_id="p-even", quantity=1, unit_price_cents=10)],
        products,
        "EDGE",
    )
    t_odd = app.tax.calculate_tax_cents(
        [OrderLine(product_id="p-odd", quantity=1, unit_price_cents=30)],
        products,
        "EDGE",
    )
    assert t_even == 0
    assert t_odd == 2
