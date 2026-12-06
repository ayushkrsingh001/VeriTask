"""Shopping cart service for ShopLite."""

from __future__ import annotations

from shoplite.errors import InvalidQuantity, NotFound
from shoplite.models import Cart, CartItem
from shoplite.repository import InMemoryRepo


class CartService:
    """Manages shopping carts and their line items."""

    def __init__(self, repo: InMemoryRepo) -> None:
        """Initialize CartService with a repository."""
        self._repo = repo

    def create_cart(self) -> Cart:
        """Create and persist a new empty shopping cart."""
        cart = Cart(id=self._repo.next_id("cart"))
        self._repo.save_cart(cart)
        return cart

    def add_item(self, cart_id: str, product_id: str, quantity: int) -> Cart:
        """Add quantity of a product to a cart, merging existing items."""
        if quantity <= 0:
            raise InvalidQuantity(f"Quantity must be positive, got {quantity}")
        cart = self._repo.get_cart(cart_id)
        self._repo.get_product(product_id)
        for item in cart.items:
            if item.product_id == product_id:
                item.quantity += quantity
                return cart
        cart.items.append(CartItem(product_id=product_id, quantity=quantity))
        return cart

    def remove_item(self, cart_id: str, product_id: str) -> Cart:
        """Remove a product line from the cart, raising NotFound if absent."""
        cart = self._repo.get_cart(cart_id)
        for idx, item in enumerate(cart.items):
            if item.product_id == product_id:
                cart.items.pop(idx)
                return cart
        raise NotFound(f"Product '{product_id}' not in cart '{cart_id}'")

    def subtotal_cents(self, cart_id: str) -> int:
        """Compute the current subtotal in cents for all items in the cart."""
        cart = self._repo.get_cart(cart_id)
        total = 0
        for item in cart.items:
            product = self._repo.get_product(item.product_id)
            total += product.price_cents * item.quantity
        return total
