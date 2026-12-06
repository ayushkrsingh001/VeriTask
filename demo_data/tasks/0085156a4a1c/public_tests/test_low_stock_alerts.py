"""Hidden tests for low_stock_alerts feature."""

from __future__ import annotations

import pytest

from shoplite import App, Product


def _add_item(app: App, pid: str, stock: int) -> None:
    app.repo.add_product(Product(id=pid, name=pid, price_cents=100, stock=stock, category="books"))

@pytest.mark.req("REQ-1")
@pytest.mark.req("REQ-3")
def test_alert_fires_at_exact_threshold_and_not_above_public(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-a", 3)

    app.inventory.reserve("p-a", 1)  # remaining = threshold + 1 -> no alert
    assert events == []

    app.inventory.reserve("p-a", 1)  # remaining = threshold -> alert!
    assert events == [("p-a", 1)]

@pytest.mark.req("REQ-5")
def test_release_never_fires_alert_public(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-rel", 1)
    app.inventory.release("p-rel", 1)
    assert events == []
