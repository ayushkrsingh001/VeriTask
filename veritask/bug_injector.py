"""Deterministic bug injection catalog for bugfix task generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BugSpec:
    """Definition of an injectable defect in ShopLite."""

    bug_id: str
    category: str
    file_path: str
    find: str
    replace: str
    title: str
    symptom: str
    contract_hint: str


BUG_CATALOG: dict[str, BugSpec] = {
    "merge_qty_overwrite": BugSpec(
        bug_id="merge_qty_overwrite",
        category="cart",
        file_path="shoplite/cart.py",
        find="                item.quantity += quantity",
        replace="                item.quantity = quantity",
        title="Fix cart quantity merging when adding the same product twice",
        symptom="Adding the same product to a cart twice does not accumulate its quantity.",
        contract_hint="CartService.add_item(self, cart_id: str, product_id: str, quantity: int) -> Cart",
    ),
    "release_off_by_one": BugSpec(
        bug_id="release_off_by_one",
        category="inventory",
        file_path="shoplite/inventory.py",
        find="        product.stock += quantity",
        replace="        product.stock += quantity - 1",
        title="Fix inventory release restoring incorrect stock count",
        symptom="Releasing reserved stock restores one fewer unit than requested.",
        contract_hint="InventoryService.release(self, product_id: str, quantity: int) -> None",
    ),
    "stock_boundary": BugSpec(
        bug_id="stock_boundary",
        category="inventory",
        file_path="shoplite/inventory.py",
        find="        if product.stock >= quantity:",
        replace="        if product.stock > quantity:",
        title="Fix stock reservation boundary preventing purchase of last unit",
        symptom="Cannot reserve or buy the last remaining unit in stock (exact stock fails with OutOfStock).",
        contract_hint="InventoryService.reserve(self, product_id: str, quantity: int) -> None",
    ),
    "remove_wrong_item": BugSpec(
        bug_id="remove_wrong_item",
        category="cart",
        file_path="shoplite/cart.py",
        find="                cart.items.pop(idx)",
        replace="                cart.items.pop(0)",
        title="Fix cart item removal deleting the wrong line",
        symptom="Removing a specific product from a multi-item cart deletes the wrong line item.",
        contract_hint="CartService.remove_item(self, cart_id: str, product_id: str) -> Cart",
    ),
    "subtotal_ignores_qty": BugSpec(
        bug_id="subtotal_ignores_qty",
        category="cart",
        file_path="shoplite/cart.py",
        find="            total += product.price_cents * item.quantity",
        replace="            total += product.price_cents",
        title="Fix cart subtotal calculation ignoring item quantity",
        symptom="Cart subtotal is wrong whenever an item has quantity greater than 1.",
        contract_hint="CartService.subtotal_cents(self, cart_id: str) -> int",
    ),
    "checkout_partial_reserve": BugSpec(
        bug_id="checkout_partial_reserve",
        category="orders",
        file_path="shoplite/orders.py",
        find=(
            "        reserved: list[tuple[str, int]] = []\n"
            "        try:\n"
            "            for line in lines:\n"
            "                self._inventory.reserve(line.product_id, line.quantity)\n"
            "                reserved.append((line.product_id, line.quantity))\n"
            "        except Exception:\n"
            "            for prod_id, qty in reserved:\n"
            "                self._inventory.release(prod_id, qty)\n"
            "            raise"
        ),
        replace=(
            "        for line in lines:\n"
            "            self._inventory.reserve(line.product_id, line.quantity)"
        ),
        title="Fix checkout leaving stock partially reserved on failure",
        symptom="Failed checkout still leaves stock reserved for earlier items in the cart.",
        contract_hint="OrderService.checkout(self, cart_id: str) -> Order",
    ),
}


def get_bug_spec(bug_id: str) -> BugSpec:
    """Return a BugSpec by ID or raise KeyError."""
    if bug_id not in BUG_CATALOG:
        raise KeyError(f"Unknown bug_id: {bug_id!r}")
    return BUG_CATALOG[bug_id]


def inject_bug(repo_dir: Path, bug_id: str) -> BugSpec:
    """Inject a single exact-match defect into repo_dir in place."""
    spec = get_bug_spec(bug_id)
    target_file = repo_dir / spec.file_path
    if not target_file.exists():
        raise FileNotFoundError(f"Bug target file missing: {target_file}")

    content = target_file.read_text(encoding="utf-8").replace("\r\n", "\n")
    occurrences = content.count(spec.find)
    if occurrences != 1:
        raise ValueError(
            f"Expected exactly 1 match for bug '{bug_id}' in {spec.file_path}, found {occurrences}"
        )

    mutated = content.replace(spec.find, spec.replace, 1)
    with target_file.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(mutated)
    return spec
