"""Domain exceptions for ShopLite."""


class ShopError(Exception):
    """Base exception for all ShopLite domain errors."""


class NotFound(ShopError):
    """Raised when a requested entity cannot be found."""


class InvalidQuantity(ShopError):
    """Raised when an item quantity is non-positive or invalid."""


class OutOfStock(ShopError):
    """Raised when requested stock exceeds available inventory."""


class EmptyCart(ShopError):
    """Raised when attempting to check out an empty cart."""
