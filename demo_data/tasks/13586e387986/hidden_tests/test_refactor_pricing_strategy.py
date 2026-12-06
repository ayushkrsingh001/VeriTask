"""Hidden tests for refactor_pricing_strategy."""

from __future__ import annotations

import pytest

from shoplite import App, OrderLine
from shoplite.orders import OrderService
from shoplite.pricing import PricingService, PricingStrategy, FlatPricing


class _HalfOffStrategy:
    def line_total_cents(self, unit_price_cents: int, quantity: int) -> int:
        return (unit_price_cents * quantity) // 2

    def subtotal_cents(self, lines: list[OrderLine]) -> int:
        return sum(self.line_total_cents(line.unit_price_cents, line.quantity) for line in lines)


@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-2")
def test_protocol_and_concrete_strategy_exist_public() -> None:
    strat = FlatPricing()
    assert isinstance(strat, PricingStrategy)
    assert isinstance(_HalfOffStrategy(), PricingStrategy)
    assert strat.line_total_cents(1500, 3) == 4500


@pytest.mark.req("REQ-2")
def test_concrete_strategy_subtotal() -> None:
    strat = FlatPricing()
    lines = [
        OrderLine(product_id="a", quantity=2, unit_price_cents=1000),
        OrderLine(product_id="b", quantity=1, unit_price_cents=500),
    ]
    assert strat.subtotal_cents(lines) == 2500


@pytest.mark.req("REQ-3")
def test_pricing_service_delegates_to_injected_strategy_public() -> None:
    svc = PricingService(strategy=_HalfOffStrategy())
    assert svc.line_total_cents(1000, 3) == 1500
    lines = [OrderLine(product_id="x", quantity=2, unit_price_cents=1000)]
    assert svc.subtotal_cents(lines) == 1000


@pytest.mark.req("REQ-3")
def test_pricing_service_default_strategy_matches_standard() -> None:
    svc = PricingService()
    assert svc.line_total_cents(1200, 2) == 2400


@pytest.mark.req("REQ-4")
@pytest.mark.req("REQ-5")
def test_order_service_honors_custom_strategy(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-book-1", 2)  # 5000 full -> 2500 half off
    seeded_app.orders.set_pricing_strategy(_HalfOffStrategy())
    order = seeded_app.orders.checkout(cart.id)
    assert order.subtotal_cents == 2500
    assert order.total_cents == 2500


@pytest.mark.req("REQ-6")
def test_default_checkout_preserves_baseline_totals(seeded_app: App) -> None:
    cart = seeded_app.cart.create_cart()
    seeded_app.cart.add_item(cart.id, "p-toy-1", 2)
    order = seeded_app.orders.checkout(cart.id)
    assert order.subtotal_cents == 3000
    assert order.total_cents == 3000
