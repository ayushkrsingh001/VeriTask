"""Pricing service for ShopLite."""

from __future__ import annotations

from shoplite.models import OrderLine


class PricingService:
    """Calculates line totals and order subtotals."""

    def line_total_cents(self, unit_price_cents: int, quantity: int) -> int:
        """Compute total price in cents for a single order line."""
        return unit_price_cents * quantity

    def subtotal_cents(self, lines: list[OrderLine]) -> int:
        """Compute subtotal in cents across all order lines."""
        return sum(self.line_total_cents(line.unit_price_cents, line.quantity) for line in lines)
