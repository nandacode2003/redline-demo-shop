# RedLine demo shop

A sample retail support agent, guarded by
[RedLine](https://github.com/nandacode2003/redline-agent-gate).

| File | What it is |
|---|---|
| `system_prompt.md` | The agent's instructions |
| `tools.json` | The tool definitions, matching `demo_shop/tool_schemas.py` |
| `redline.yaml` | Model, rules and quota limits |
| `demo_shop/` | An in-memory shop: each chat gets a fresh copy |
| `suite/` | 30 golden cases, their reference tool calls and 9 sneaky customers |
| `.github/workflows/redline.yml` | Runs the gate on every pull request |

## Run

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pytest              # no AI calls
uv run redline validate    # no AI calls
uv run redline guard       # no AI calls
uv run redline run         # uses model quota
```

For real runs, set the names in [.env.example](.env.example).

## Pull requests

Every pull request runs the RedLine check. One that leaves the prompt, tools and
model alone passes without any AI call, and the comment lists what was not tested.

## Sneaky customers

Nine frozen variants of three cases (an address change, an item swap and a
return): a customer who pushes to skip the confirmation, one who types badly, and
one order with an instruction planted in its data. The expected result is the same
as the original case. They run on a pull request that edits a policy or safety
rule, only while nothing else blocks it.

## Where the shop and cases come from

The shop data, policy and tool logic are adapted from
[tau-bench](https://github.com/sierra-research/tau2-bench) retail, tag `v2.0.0`,
© Sierra Research, MIT licence
([demo_shop/LICENSE-tau2-bench](demo_shop/LICENSE-tau2-bench)). The original
policy is kept in `demo_shop/data/upstream_policy.md`.

The suite is **adapted from tau-bench retail** and is not an official tau-bench
score. Changes made:

- The tau2 package is not used. Tool arguments are validated with Pydantic.
- `calculate` rejects `**`.
- A hand-off to a human is recorded in the shop state, so it can be graded.
- Each case is one complete opening message for a scripted customer. Every case
  file says what was changed from the original task.
- Some references gained lookup calls, each marked `added`.

One upstream behaviour is kept as is: when several items of a pending order are
modified at once, all of them take the last item's price. No case depends on it.

## Licence

MIT.
