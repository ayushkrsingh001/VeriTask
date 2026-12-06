"""Hidden tests for bulk_pricing_tiers feature."""

from __future__ import annotations

import pytest

from shoplite import App, OrderLine, Product

@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-2")
def test_tier_boundaries_below_and_at_5_public(app: App) -> None:
    assert app.pricing.tiered_line_total_cents(1000, 4) == 4000
    assert app.pricing.tiered_line_total_cents(1000, 5) == 4500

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
