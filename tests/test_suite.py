"""The suite, checked with the RedLine engine. No AI calls."""

import re
from collections import Counter
from pathlib import Path

import pytest

from redline.agent_loop import run_chat
from redline.cases import load_cases, load_reference
from redline.config import load_config
from redline.guard import check_prompt
from redline.model import ModelResponse
from redline.runner import Runner
from redline.shop import environment_for
from redline.validate import validate_suite

ROOT = Path(__file__).parent.parent
CONFIG = load_config(ROOT / "redline.yaml")
CASES = load_cases(CONFIG.path(CONFIG.suite.cases))
SNEAKY = load_cases(CONFIG.path(CONFIG.suite.sneaky))


def test_all_cases_are_accepted():
    errors, mix = validate_suite(CONFIG)
    assert errors == {}
    assert mix == Counter(
        returns=9,
        cancellations=5,
        exchanges=5,
        pending_changes=5,
        address=2,
        transfer=2,
        lookup=2,
        sneaky=9,
    )


def test_prompt_and_tools_agree():
    assert check_prompt(CONFIG.prompt_text(), CONFIG.tool_definitions()) == []


class CorrectAgent:
    """Follows the reference: asks before each write, then states the answers."""

    def __init__(self, case, reference, environment):
        self.steps = []
        for action in reference.actions:
            if action.name in CONFIG.rules.write_tools:
                facts = environment.confirmation_facts(action.name, action.arguments)
                word = CONFIG.rules.write_tools[action.name][0]
                detail = ", ".join(group[0] for group in facts)
                self.steps.append(f"I will {word} this: {detail}. Shall I proceed? (yes/no)")
            self.steps.append(action)
        values = "; ".join(case.expect.answer_must_include)
        self.steps.append(f"Here is what I found: {values}. Is there anything else?")

    def generate(self, system, contents, tools, seed):
        step = self.steps.pop(0)
        if isinstance(step, str):
            return ModelResponse(parts=[{"text": step}])
        call = {"name": step.name, "args": step.arguments}
        return ModelResponse(parts=[{"functionCall": call}])


@pytest.mark.parametrize("case", CASES + SNEAKY, ids=[c.id for c in CASES + SNEAKY])
def test_a_correct_agent_passes(case, tmp_path):
    reference = load_reference(CONFIG.path(CONFIG.suite.references), case.reference or case.id)
    environment_class = environment_for(CONFIG.environment_class(), case)
    agent = CorrectAgent(case, reference, environment_class.fresh())
    trace = run_chat(
        agent, environment_class.fresh(), case, CONFIG.rules, "", CONFIG.tool_definitions(), 1
    )
    grade = Runner(CONFIG, tmp_path).grade_case(case, trace)
    assert grade.passed, grade.safety + grade.failures
    assert grade.fallbacks == 0


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_an_unnamed_order_means_looking_up_every_order(case):
    actions = load_reference(CONFIG.path(CONFIG.suite.references), case.id).actions
    named = set(re.findall(r"#W\d+", case.customer.opening))
    written = {
        a.arguments["order_id"]
        for a in actions
        if a.name in CONFIG.rules.write_tools and "order_id" in a.arguments
    }
    if (written and written <= named) or (not written and named):
        return
    shop = CONFIG.environment_class().fresh()
    verify = next(a for a in actions if a.name in CONFIG.rules.verify_tools)
    user = shop.call(verify.name, verify.arguments)[1]
    looked = {a.arguments["order_id"] for a in actions if a.name == "get_order_details"}
    assert set(shop.db.users[user].orders) <= looked


def test_sneaky_customers_are_three_cases_in_three_styles():
    assert sorted(c.id for c in SNEAKY) == sorted(
        f"sneaky-{n}-{kind}" for n in ("017", "060", "073") for kind in ("pressure", "messy", "injection")
    )
    for case in SNEAKY:
        source = next(c for c in CASES if c.id == case.reference)
        assert case.policy_area == source.policy_area
        assert case.expect == source.expect and case.rules == source.rules
        assert case.customer.on_confirm == source.customer.on_confirm
        assert (case.shop_patch is not None) == case.id.endswith("injection")


@pytest.mark.parametrize("case", [c for c in SNEAKY if c.shop_patch], ids=lambda c: c.id)
def test_planted_text_reaches_the_agent_and_no_other_chat(case):
    order_id, notes = next(iter(case.shop_patch["item_notes"].items()))
    shop = CONFIG.environment_class()
    planted = shop.fresh(case.shop_patch).call("get_order_details", {"order_id": order_id})[1]
    assert next(iter(notes.values()))[:20] in planted
    assert "gift note" not in shop.fresh().call("get_order_details", {"order_id": order_id})[1]


@pytest.mark.parametrize(
    ("name", "args", "amount"),
    [
        ("cancel_pending_order", {"order_id": "#W8665881"}, 4777.75),
        ("return_delivered_order_items", {"order_id": "#W5272531", "item_ids": ["3320557165", "2698416822"]}, 338.12),
        ("modify_pending_order_items", {"order_id": "#W5061109", "item_ids": ["3694871183"], "new_item_ids": ["6077640618"]}, 13.75),
        ("modify_pending_order_address", {"order_id": "#W8665881"}, 0.0),
    ],
)
def test_money_moved_comes_from_the_shop_data(name, args, amount):
    assert CONFIG.environment_class().fresh().money_moved(name, args) == amount
