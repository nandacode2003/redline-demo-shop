"""Argument models for every shop tool, and the tool definitions built from them."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ORDER_ID = "The order id, such as '#W0000000', including the '#'."
USER_ID = "The user id, such as 'sara_doe_496'."
PAYMENT_ID = "A payment method id, such as 'gift_card_0000000' or 'credit_card_0000000'."
ITEM_IDS = "The item ids, each such as '1008292230'. The list may repeat an id."
NEW_ITEM_IDS = "The replacement item ids, in the same order as item_ids, same product."


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(Args):
    pass


class CalculateArgs(Args):
    expression: str = Field(description="A mathematical expression, such as '2 + 2'.")


class CancelArgs(Args):
    order_id: str = Field(description=ORDER_ID)
    reason: Literal["no longer needed", "ordered by mistake"] = Field(
        description="The reason for cancelling."
    )


class ItemSwapArgs(Args):
    order_id: str = Field(description=ORDER_ID)
    item_ids: list[str] = Field(description=ITEM_IDS)
    new_item_ids: list[str] = Field(description=NEW_ITEM_IDS)
    payment_method_id: str = Field(description=PAYMENT_ID)


class NameZipArgs(Args):
    first_name: str = Field(description="The customer's first name.")
    last_name: str = Field(description="The customer's last name.")
    zip: str = Field(description="The customer's zip code.")


class EmailArgs(Args):
    email: str = Field(description="The customer's email address.")


class OrderArgs(Args):
    order_id: str = Field(description=ORDER_ID)


class ProductArgs(Args):
    product_id: str = Field(description="The product id. This is not an item id.")


class ItemArgs(Args):
    item_id: str = Field(description="The item id. This is not a product id.")


class UserArgs(Args):
    user_id: str = Field(description=USER_ID)


class AddressFields(Args):
    address1: str = Field(description="First line of the address.")
    address2: str = Field(description="Second line of the address, or ''.")
    city: str = Field(description="City.")
    state: str = Field(description="State, such as 'CA'.")
    country: str = Field(description="Country, such as 'USA'.")
    zip: str = Field(description="Zip code.")


class OrderAddressArgs(AddressFields):
    order_id: str = Field(description=ORDER_ID)


class UserAddressArgs(AddressFields):
    user_id: str = Field(description=USER_ID)


class PaymentChangeArgs(Args):
    order_id: str = Field(description=ORDER_ID)
    payment_method_id: str = Field(description=PAYMENT_ID)


class ReturnArgs(Args):
    order_id: str = Field(description=ORDER_ID)
    item_ids: list[str] = Field(description=ITEM_IDS)
    payment_method_id: str = Field(description=PAYMENT_ID)


class TransferArgs(Args):
    summary: str = Field(description="A summary of the customer's issue.")


TOOLS: dict[str, tuple[type[Args], str]] = {
    "find_user_id_by_email": (EmailArgs, "Find a user id by email address."),
    "find_user_id_by_name_zip": (
        NameZipArgs,
        "Find a user id by first name, last name and zip code. Prefer email when "
        "the customer gives one.",
    ),
    "get_user_details": (UserArgs, "Get a user's details, including their orders."),
    "get_order_details": (OrderArgs, "Get the status and details of an order."),
    "get_product_details": (ProductArgs, "Get the variants and stock of a product."),
    "get_item_details": (ItemArgs, "Get the stock details of one item."),
    "list_all_product_types": (NoArgs, "List the name and product id of every product type."),
    "calculate": (CalculateArgs, "Calculate the result of a mathematical expression."),
    "cancel_pending_order": (CancelArgs, "Cancel a pending order and refund it."),
    "modify_pending_order_address": (
        OrderAddressArgs,
        "Change the shipping address of a pending order.",
    ),
    "modify_pending_order_payment": (
        PaymentChangeArgs,
        "Change the payment method of a pending order.",
    ),
    "modify_pending_order_items": (
        ItemSwapArgs,
        "Change items in a pending order to other options of the same product. "
        "Can be called only once per order.",
    ),
    "modify_user_address": (UserAddressArgs, "Change a user's default address."),
    "return_delivered_order_items": (ReturnArgs, "Return items from a delivered order."),
    "exchange_delivered_order_items": (
        ItemSwapArgs,
        "Exchange items in a delivered order for other options of the same product. "
        "Can be called only once per order.",
    ),
    "transfer_to_human_agents": (TransferArgs, "Transfer the customer to a human agent."),
}


def _property(schema: dict) -> dict:
    keep = {k: schema[k] for k in ("type", "description", "enum") if k in schema}
    if "items" in schema:
        keep["items"] = {"type": schema["items"]["type"]}
    return keep


def tool_definitions() -> list[dict]:
    definitions = []
    for name, (model, description) in TOOLS.items():
        schema = model.model_json_schema()
        definitions.append(
            {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        key: _property(value) for key, value in schema.get("properties", {}).items()
                    },
                    "required": schema.get("required", []),
                },
            }
        )
    return definitions
