"""Application container and builder for ShopLite."""

from __future__ import annotations

from dataclasses import dataclass

from shoplite.cart import CartService
from shoplite.clock import Clock
from shoplite.inventory import InventoryService
from shoplite.orders import OrderService
from shoplite.pricing import PricingService
from shoplite.repository import InMemoryRepo


@dataclass
class App:
    """Top-level container wiring all ShopLite services."""

    repo: InMemoryRepo
    clock: Clock
    cart: CartService
    inventory: InventoryService
    pricing: PricingService
    orders: OrderService


def build_app(clock: Clock | None = None) -> App:
    """Construct a fresh ShopLite App instance with an optional injected Clock."""
    clk = clock if clock is not None else Clock()
    repo = InMemoryRepo()
    inventory = InventoryService(repo)
    pricing = PricingService()
    cart = CartService(repo)
    orders = OrderService(repo, inventory, pricing, clk)
    return App(
        repo=repo,
        clock=clk,
        cart=cart,
        inventory=inventory,
        pricing=pricing,
        orders=orders,
    )
