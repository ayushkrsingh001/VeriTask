"""Tests for InventoryService."""

from __future__ import annotations

import pytest

from shoplite import App, InvalidQuantity, NotFound, OutOfStock


def test_available_returns_stock(seeded_app: App) -> None:
    assert seeded_app.inventory.available("p-book-1") == 10
    assert seeded_app.inventory.available("p-toy-2") == 2


def test_available_unknown_product_raises(seeded_app: App) -> None:
    with pytest.raises(NotFound):
        seeded_app.inventory.available("unknown")


def test_reserve_decrements_stock(seeded_app: App) -> None:
    seeded_app.inventory.reserve("p-book-1", 4)
    assert seeded_app.inventory.available("p-book-1") == 6


def test_reserve_exact_stock_reaches_zero(seeded_app: App) -> None:
    seeded_app.inventory.reserve("p-toy-2", 2)
    assert seeded_app.inventory.available("p-toy-2") == 0


def test_reserve_exceeding_stock_raises_out_of_stock(seeded_app: App) -> None:
    with pytest.raises(OutOfStock):
        seeded_app.inventory.reserve("p-toy-2", 3)
    assert seeded_app.inventory.available("p-toy-2") == 2


def test_reserve_invalid_quantity_raises(seeded_app: App) -> None:
    with pytest.raises(InvalidQuantity):
        seeded_app.inventory.reserve("p-book-1", 0)


def test_release_restores_stock(seeded_app: App) -> None:
    seeded_app.inventory.reserve("p-book-2", 3)
    seeded_app.inventory.release("p-book-2", 2)
    assert seeded_app.inventory.available("p-book-2") == 4


def test_release_full_quantity(seeded_app: App) -> None:
    seeded_app.inventory.reserve("p-food-1", 5)
    seeded_app.inventory.release("p-food-1", 5)
    assert seeded_app.inventory.available("p-food-1") == 15


def test_release_invalid_quantity_raises(seeded_app: App) -> None:
    with pytest.raises(InvalidQuantity):
        seeded_app.inventory.release("p-book-1", -1)
