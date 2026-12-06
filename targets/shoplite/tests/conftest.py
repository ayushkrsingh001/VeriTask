"""Shared pytest fixtures for ShopLite tests."""

from __future__ import annotations

from datetime import datetime

import pytest

from shoplite import App, Clock, Product, build_app


@pytest.fixture
def app() -> App:
    """Return a fresh ShopLite App with deterministic clock at 2025-01-01."""
    return build_app(Clock(datetime(2025, 1, 1, 0, 0, 0)))


@pytest.fixture
def seeded_app(app: App) -> App:
    """Return an App pre-populated with 5 deterministic products."""
    products = [
        Product(id="p-book-1", name="Clean Code", price_cents=2500, stock=10, category="books"),
        Product(id="p-book-2", name="Design Patterns", price_cents=4000, stock=5, category="books"),
        Product(id="p-toy-1", name="Wooden Blocks", price_cents=1500, stock=8, category="toys"),
        Product(id="p-toy-2", name="Robot Kit", price_cents=6000, stock=2, category="toys"),
        Product(id="p-food-1", name="Artisan Honey", price_cents=1200, stock=15, category="food"),
    ]
    for p in products:
        app.repo.add_product(p)
    return app
