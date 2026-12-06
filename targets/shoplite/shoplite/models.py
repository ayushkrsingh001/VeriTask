"""Core dataclass models for ShopLite."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Product:
    """Catalog product with integer price in cents and stock count."""

    id: str
    name: str
    price_cents: int
    stock: int
    category: str


@dataclass
class CartItem:
    """Single product line inside a shopping cart."""

    product_id: str
    quantity: int


@dataclass
class Cart:
    """Shopping cart holding a list of CartItem entries."""

    id: str
    items: list[CartItem] = field(default_factory=list)


@dataclass
class OrderLine:
    """Snapshot line item inside a placed or cancelled order."""

    product_id: str
    quantity: int
    unit_price_cents: int


@dataclass
class Order:
    """Order record created upon checkout."""

    id: str
    cart_id: str
    lines: list[OrderLine]
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    total_cents: int
    status: str
    created_at: datetime
