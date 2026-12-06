"""Order checkout and retrieval service for ShopLite."""

from __future__ import annotations

from shoplite.clock import Clock
from shoplite.errors import EmptyCart
from shoplite.inventory import InventoryService
from shoplite.models import Order, OrderLine
from shoplite.pricing import PricingService
from shoplite.repository import InMemoryRepo


class OrderService:
    """Orchestrates cart checkout and order lookup."""

    def __init__(
        self,
        repo: InMemoryRepo,
        inventory: InventoryService,
        pricing: PricingService,
        clock: Clock,
    ) -> None:
        """Initialize OrderService with required collaborators."""
        self._repo = repo
        self._inventory = inventory
        self._pricing = pricing
        self._clock = clock

    def checkout(self, cart_id: str) -> Order:
        """Convert a non-empty cart into a placed Order, reserving stock atomically."""
        cart = self._repo.get_cart(cart_id)
        if not cart.items:
            raise EmptyCart(f"Cart '{cart_id}' is empty")

        lines: list[OrderLine] = []
        for item in cart.items:
            product = self._repo.get_product(item.product_id)
            lines.append(
                OrderLine(
                    product_id=item.product_id,
                    quantity=item.quantity,
                    unit_price_cents=product.price_cents,
                )
            )

        subtotal = self._pricing.subtotal_cents(lines)

        reserved: list[tuple[str, int]] = []
        try:
            for line in lines:
                self._inventory.reserve(line.product_id, line.quantity)
                reserved.append((line.product_id, line.quantity))
        except Exception:
            for prod_id, qty in reserved:
                self._inventory.release(prod_id, qty)
            raise

        order = Order(
            id=self._repo.next_id("order"),
            cart_id=cart.id,
            lines=lines,
            subtotal_cents=subtotal,
            discount_cents=0,
            tax_cents=0,
            total_cents=subtotal,
            status="PLACED",
            created_at=self._clock.now(),
        )
        self._repo.save_order(order)
        return order

    def get(self, order_id: str) -> Order:
        """Retrieve a placed or cancelled order by ID."""
        return self._repo.get_order(order_id)
