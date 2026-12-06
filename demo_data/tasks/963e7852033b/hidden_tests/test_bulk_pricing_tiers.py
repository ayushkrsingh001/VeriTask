"""Hidden tests for bulk_pricing_tiers feature."""

from __future__ import annotations

import pytest

from shoplite import App, OrderLine, Product


@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-2")
def test_tier_boundaries_below_and_at_5_public(app: App) -> None:
    assert app.pricing.tiered_line_total_cents(1000, 4) == 4000
    assert app.pricing.tiered_line_total_cents(1000, 5) == 4500


@pytest.mark.req("REQ-2")
def test_upper_tier_boundary_at_9_and_10(app: App) -> None:
    assert app.pricing.tiered_line_total_cents(1000, 9) == 8100
    assert app.pricing.tiered_line_total_cents(1000, 10) == 9000


@pytest.mark.req("REQ-3")
def test_tier_basis_mixed_cart_same_category_public(app: App) -> None:
    p1 = Product(id="b1", name="Book 1", price_cents=1000, stock=20, category="books")
    p2 = Product(id="b2", name="Book 2", price_cents=1000, stock=20, category="books")
    app.repo.add_product(p1)
    app.repo.add_product(p2)
    lines = [
        OrderLine(product_id="b1", quantity=3, unit_price_cents=1000),
        OrderLine(product_id="b2", quantity=2, unit_price_cents=1000),
    ]
    subtotal = app.pricing.subtotal_cents(lines, products=app.repo.products)
    # Combined category quantity is 5 -> 10% off each line
    assert subtotal == 4500


@pytest.mark.req("REQ-4")
def test_bulk_rounding_half_cent_edge(app: App) -> None:
    # 5 * 101 = 505; 10% = 50.5 -> floor discount 50 (455) vs half_up discount 51 (454)
    total = app.pricing.tiered_line_total_cents(101, 5)
    assert total == 455


@pytest.mark.req("REQ-5")
def test_checkout_applies_bulk_pricing(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 5)  # 5 * 2500 = 12500 -> 10% off = 11250
    order = seeded_app.orders.checkout(cart.id)
    assert order.subtotal_cents == 11250
    assert order.total_cents == 11250


@pytest.mark.req("REQ-6")
def test_non_bulk_quantities_unchanged(seeded_app: App) -> None:
    assert seeded_app.pricing.tiered_line_total_cents(1000, 3) == 3000
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)
    seeded_app.cart.add_item(cart.id, "p-toy-1", 2)
    order = seeded_app.orders.checkout(cart.id)
    assert order.subtotal_cents == 8000
    assert order.total_cents == 8000
