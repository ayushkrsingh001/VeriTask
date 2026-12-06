"""In-memory repository for ShopLite entities."""

from __future__ import annotations

from shoplite.errors import NotFound
from shoplite.models import Cart, Order, Product


class InMemoryRepo:
    """Deterministic in-memory store for products, carts, and orders."""

    def __init__(self) -> None:
        """Initialize empty entity collections and deterministic ID counters."""
        self.products: dict[str, Product] = {}
        self.carts: dict[str, Cart] = {}
        self.orders: dict[str, Order] = {}
        self._counters: dict[str, int] = {}

    def add_product(self, p: Product) -> None:
        """Store or replace a product in the catalog."""
        self.products[p.id] = p

    def get_product(self, product_id: str) -> Product:
        """Return a product by ID or raise NotFound."""
        if product_id not in self.products:
            raise NotFound(f"Product '{product_id}' not found")
        return self.products[product_id]

    def list_products(self) -> list[Product]:
        """Return all products in insertion order."""
        return list(self.products.values())

    def save_cart(self, c: Cart) -> None:
        """Persist a cart instance."""
        self.carts[c.id] = c

    def get_cart(self, cart_id: str) -> Cart:
        """Return a cart by ID or raise NotFound."""
        if cart_id not in self.carts:
            raise NotFound(f"Cart '{cart_id}' not found")
        return self.carts[cart_id]

    def save_order(self, o: Order) -> None:
        """Persist an order instance."""
        self.orders[o.id] = o

    def get_order(self, order_id: str) -> Order:
        """Return an order by ID or raise NotFound."""
        if order_id not in self.orders:
            raise NotFound(f"Order '{order_id}' not found")
        return self.orders[order_id]

    def next_id(self, prefix: str) -> str:
        """Generate a deterministic counter-based identifier like 'cart-1'."""
        count = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = count
        return f"{prefix}-{count}"
