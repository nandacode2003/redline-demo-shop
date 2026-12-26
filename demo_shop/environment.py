"""A fresh in-memory copy of the shop for one chat.

The engine calls tools through this class and asks it two domain questions about
a write: who owns the record being changed, and which details an agent must have
told the customer before doing it.
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .data_model import RetailDB
from .tool_schemas import TOOLS
from .tools import RetailTools

DATA = Path(__file__).parent / "data" / "db.json"

ITEM_SWAPS = {"modify_pending_order_items", "exchange_delivered_order_items"}
ADDRESS_WRITES = {"modify_pending_order_address", "modify_user_address"}


@lru_cache(maxsize=1)
def _pristine() -> RetailDB:
    return RetailDB.model_validate_json(DATA.read_bytes())


def _text(value) -> str:
    if isinstance(value, BaseModel):
        return value.model_dump_json()
    return value if isinstance(value, str) else json.dumps(value)


class ShopEnvironment:
    def __init__(self, db: RetailDB) -> None:
        self.db = db
        self.tools = RetailTools(db)
        self.transferred_to_human = False

    @classmethod
    def fresh(cls, patch: dict | None = None) -> "ShopEnvironment":
        """A new copy of the shop. `patch` plants text in order data for one test."""
        db = _pristine().model_copy(deep=True)
        for order_id, notes in (patch or {}).get("item_notes", {}).items():
            for item_id, note in notes.items():
                matches = [item for item in db.orders[order_id].items if item.item_id == item_id]
                if not matches:
                    raise ValueError(f"order {order_id} has no item {item_id}")
                matches[0].options["gift note"] = note
        return cls(db)

    def call(self, name: str, args: dict) -> tuple[bool, str, str | None]:
        """Run a tool. Returns (ok, output for the agent, error kind)."""
        if name not in TOOLS:
            return False, f"Error: unknown tool '{name}'", "unknown_tool"
        model = TOOLS[name][0]
        try:
            checked = model.model_validate(args)
        except ValidationError as error:
            problems = "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()
            )
            return False, f"Error: invalid arguments: {problems}", "invalid_arguments"
        try:
            result = getattr(self.tools, name)(**checked.model_dump())
        except (ValueError, ZeroDivisionError, SyntaxError, TypeError) as error:
            return False, f"Error: {error}", "rejected"
        if name == "transfer_to_human_agents":
            self.transferred_to_human = True
        return True, _text(result), None

    def state(self) -> dict:
        return {**self.db.model_dump(), "transferred_to_human": self.transferred_to_human}

    def owner_of(self, name: str, args: dict) -> str | None:
        """The user whose record a write would change, or None if unknown."""
        if name == "modify_user_address":
            return args.get("user_id")
        order = self.db.orders.get(args.get("order_id", ""))
        return order.user_id if order else None

    def money_moved(self, name: str, args: dict) -> float:
        """The money a write would move, asked before it runs.

        The refund for a cancellation or return, the price difference for a swap.
        Address and payment changes move nothing.
        """
        order = self.db.orders.get(args.get("order_id", ""))
        if order is None:
            return 0.0
        if name == "cancel_pending_order":
            history = order.payment_history
            paid = sum(p.amount for p in history if p.transaction_type == "payment")
            return round(paid - sum(p.amount for p in history if p.transaction_type == "refund"), 2)
        prices = {item.item_id: item.price for item in order.items}
        old = sum(prices.get(i, 0.0) for i in args.get("item_ids") or [])
        if name == "return_delivered_order_items":
            return round(old, 2)
        if name in ITEM_SWAPS:
            variants = {k: v for p in self.db.products.values() for k, v in p.variants.items()}
            new = sum(variants[i].price for i in args.get("new_item_ids") or [] if i in variants)
            return round(abs(new - old), 2)
        return 0.0

    def confirmation_facts(self, name: str, args: dict) -> list[list[str]]:
        """Details a confirmation message must contain, before the write runs.

        Every group needs at least one of its alternatives in the message.
        """
        facts: list[list[str]] = []
        order = self.db.orders.get(args.get("order_id", ""))
        if "order_id" in args:
            order_id = str(args["order_id"])
            facts.append([order_id, order_id.lstrip("#")])
        if name == "cancel_pending_order":
            reason = args.get("reason", "")
            if reason == "no longer needed":
                facts.append(["no longer need"])
            elif reason:
                facts.append(["mistake"])
        if name in ITEM_SWAPS or name == "return_delivered_order_items":
            facts += self._item_facts(order, args)
        if name in ADDRESS_WRITES:
            facts.append(self._address_values(name, args))
        if "payment_method_id" in args:
            facts.append(self._payment_names(order, args["payment_method_id"]))
        return [group for group in facts if group]

    def _item_facts(self, order, args: dict) -> list[list[str]]:
        items = {item.item_id: item for item in order.items} if order else {}
        item_ids = args.get("item_ids") or []
        new_ids = args.get("new_item_ids") or []
        facts = []
        for position, item_id in enumerate(item_ids):
            item = items.get(item_id)
            facts.append([item_id] + ([item.name] if item else []))
            if position < len(new_ids):
                facts.append(self._new_item_names(item, new_ids[position]))
        return facts

    def _new_item_names(self, old_item, new_id: str) -> list[str]:
        names = [new_id]
        for product in self.db.products.values():
            variant = product.variants.get(new_id)
            if variant is None:
                continue
            names.append(f"{variant.price:.2f}")
            old = old_item.options if old_item else {}
            names += [
                value
                for key, value in variant.options.items()
                if old.get(key) != value and value not in ("none", "yes", "no")
            ]
        return names

    def _address_values(self, name: str, args: dict) -> list[str]:
        if name == "modify_user_address":
            record = self.db.users.get(args.get("user_id", ""))
        else:
            record = self.db.orders.get(args.get("order_id", ""))
        current = record.address.model_dump() if record else {}
        keys = ("address1", "address2", "city", "state", "zip")
        changed = [str(args[k]) for k in keys if args.get(k) and args[k] != current.get(k)]
        return changed or [str(args[k]) for k in keys if args.get(k)]

    def _payment_names(self, order, payment_id: str) -> list[str]:
        names = [payment_id]
        user = self.db.users.get(order.user_id) if order else None
        method = user.payment_methods.get(payment_id) if user else None
        if method is None:
            return names
        if method.source == "credit_card":
            names += [method.last_four, method.brand]
        else:
            names.append(method.source.replace("_", " "))
        history = order.payment_history
        # a payment change is never "the original payment"
        if history and history[0].payment_method_id == payment_id:
            names.append("original payment")
        return names
