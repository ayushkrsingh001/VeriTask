"""Inventory management service for ShopLite."""

from __future__ import annotations

from shoplite.errors import InvalidQuantity, OutOfStock
from shoplite.repository import InMemoryRepo


class InventoryService:
    """Tracks and reserves product stock levels."""

    def __init__(self, repo: InMemoryRepo) -> None:
        """Initialize InventoryService with a repository."""
        self._repo = repo

    def available(self, product_id: str) -> int:
        """Return available stock count for a product."""
        return self._repo.get_product(product_id).stock

    def reserve(self, product_id: str, quantity: int) -> None:
        """Reserve stock for a product, raising OutOfStock if insufficient."""
        if quantity <= 0:
            raise InvalidQuantity(f"Quantity must be positive, got {quantity}")
        product = self._repo.get_product(product_id)
        if product.stock >= quantity:
            product.stock -= quantity
        else:
            raise OutOfStock(
                f"Insufficient stock for '{product_id}': requested {quantity}, available {product.stock}"
            )

    def release(self, product_id: str, quantity: int) -> None:
        """Release previously reserved stock back into inventory."""
        if quantity <= 0:
            raise InvalidQuantity(f"Quantity must be positive, got {quantity}")
        product = self._repo.get_product(product_id)
        product.stock += quantity
