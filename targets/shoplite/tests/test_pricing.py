"""Tests for PricingService and Clock."""

from __future__ import annotations

from datetime import datetime

from shoplite import App, OrderLine


def test_line_total_cents_single_unit(app: App) -> None:
    assert app.pricing.line_total_cents(1999, 1) == 1999


def test_line_total_cents_multiple_units(app: App) -> None:
    assert app.pricing.line_total_cents(2500, 4) == 10000


def test_subtotal_cents_multiple_lines(app: App) -> None:
    lines = [
        OrderLine(product_id="a", quantity=2, unit_price_cents=500),
        OrderLine(product_id="b", quantity=3, unit_price_cents=1200),
    ]
    assert app.pricing.subtotal_cents(lines) == 4600


def test_subtotal_cents_empty_lines(app: App) -> None:
    assert app.pricing.subtotal_cents([]) == 0


def test_clock_deterministic_initial_and_advance(app: App) -> None:
    assert app.clock.now() == datetime(2025, 1, 1, 0, 0, 0)
    app.clock.advance(minutes=45)
    assert app.clock.now() == datetime(2025, 1, 1, 0, 45, 0)
