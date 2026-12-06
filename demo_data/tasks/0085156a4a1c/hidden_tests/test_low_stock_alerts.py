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


@pytest.mark.req("REQ-2")
def test_zero_stock_alert_policy(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-z", 1)

    app.inventory.reserve("p-z", 1)  # remaining = 0
    assert events == [("p-z", 0)]


@pytest.mark.req("REQ-4")
def test_alert_fire_frequency_and_release_reset(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-f", 2)

    app.inventory.reserve("p-f", 1)  # remaining = threshold -> 1st trigger
    assert events == [("p-f", 1)]
    app.inventory.reserve("p-f", 1)  # remaining = 0
    app.inventory.release("p-f", 1)  # remaining = 1 (must NOT reset)
    app.inventory.reserve("p-f", 1)  # still suppressed
    assert len(events) == 1
    app.inventory.release("p-f", 2)  # remaining = 2 (> 1 -> resets)
    app.inventory.reserve("p-f", 1)  # remaining = 1 -> 2nd trigger
    assert len(events) == 2


@pytest.mark.req("REQ-4")
def test_repeat_reserve_within_positive_range(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-r", 3)
    app.inventory.reserve("p-r", 2)  # remaining = threshold
    assert len(events) == 1


@pytest.mark.req("REQ-5")
def test_release_never_fires_alert_public(app: App) -> None:
    events: list[tuple[str, int]] = []
    app.inventory.register_alert_handler(lambda pid, rem: events.append((pid, rem)))
    _add_item(app, "p-rel", 1)
    app.inventory.release("p-rel", 1)
    assert events == []


@pytest.mark.req("REQ-6")
def test_multiple_handlers_called_in_order(app: App) -> None:
    order: list[str] = []
    app.inventory.register_alert_handler(lambda pid, rem: order.append(f"h1:{pid}:{rem}"))
    app.inventory.register_alert_handler(lambda pid, rem: order.append(f"h2:{pid}:{rem}"))
    _add_item(app, "p-m", 1)
    _add_item(app, "p-m2", 2)
    app.inventory.reserve("p-m2", 1)
    assert order == ["h1:p-m2:1", "h2:p-m2:1"]
