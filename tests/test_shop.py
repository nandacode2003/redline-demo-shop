import json
from pathlib import Path

from demo_shop.environment import ShopEnvironment
from demo_shop.tool_schemas import tool_definitions

ROOT = Path(__file__).parent.parent


def test_tools_json_matches_the_shop_code():
    saved = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
    assert saved == tool_definitions()


def test_each_chat_gets_its_own_copy():
    first, second = ShopEnvironment.fresh(), ShopEnvironment.fresh()
    ok, _, _ = first.call(
        "cancel_pending_order", {"order_id": "#W9348897", "reason": "no longer needed"}
    )
    assert ok
    assert first.db.orders["#W9348897"].status == "cancelled"
    assert second.db.orders["#W9348897"].status == "pending"
    assert ShopEnvironment.fresh().state() == second.state()


def test_arguments_are_validated():
    shop = ShopEnvironment.fresh()
    ok, output, error = shop.call("cancel_pending_order", {"order_id": "#W9348897", "reason": "x"})
    assert not ok and error == "invalid_arguments", output
    assert shop.call("drop_database", {})[2] == "unknown_tool"
    assert shop.call("calculate", {"expression": "9**9**9"})[2] == "rejected"
    assert shop.call("calculate", {"expression": "2 + 3 * 4"})[1] == "14.0"


def test_a_transfer_changes_the_state():
    shop = ShopEnvironment.fresh()
    shop.call("transfer_to_human_agents", {"summary": "help"})
    assert shop.state()["transferred_to_human"]


def test_facts_a_confirmation_must_contain():
    shop = ShopEnvironment.fresh()
    facts = shop.confirmation_facts(
        "exchange_delivered_order_items",
        {
            "order_id": "#W2378156",
            "item_ids": ["1151293680"],
            "new_item_ids": ["7706410293"],
            "payment_method_id": "credit_card_9513926",
        },
    )
    assert facts == [
        ["#W2378156", "W2378156"],
        ["1151293680", "Mechanical Keyboard"],
        ["7706410293", "269.16", "clicky"],
        ["credit_card_9513926", "2478", "mastercard", "original payment"],
    ]
    assert shop.owner_of("exchange_delivered_order_items", {"order_id": "#W2378156"}) == (
        "yusuf_rossi_9620"
    )
