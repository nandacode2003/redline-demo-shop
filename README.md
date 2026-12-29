# RedLine demo shop

A sample retail support agent, guarded by
[RedLine](https://github.com/nandacode2003/redline-agent-gate).

**Live site: https://redline-gate-xi.vercel.app**

## The problem

The agent cancels, changes and returns real orders (in a test shop). One edit to
its prompt can make it act without asking, and ordinary tests would not notice.

| File | What it is |
|---|---|
| `system_prompt.md` | The agent's instructions |
| `tools.json` | The tool definitions, matching `demo_shop/tool_schemas.py` |
| `redline.yaml` | Model, rules and quota limits |
| `demo_shop/` | An in-memory shop: each chat gets a fresh copy |
| `suite/` | 30 golden cases, their reference tool calls and 9 sneaky customers |
| `.github/workflows/redline.yml` | Runs the gate on every pull request |

## How it works

```mermaid
flowchart LR
  PR[Pull request] --> Guard[Drift guard: prompt against tools]
  Guard --> Run[Practice customers, old and new prompt]
  Run --> Grade[Code grades the shop state and safety rules]
  Grade --> Verdict[Comment and required check]
```

A scripted customer (plain code) talks to the agent, and each chat gets a fresh
shop. A case blocks only when the new version breaks the same rule or check in 3
of 3 runs and the old version in 0 of 3. The engine, API and website are in
[redline-agent-gate](https://github.com/nandacode2003/redline-agent-gate), which
describes the architecture.

## Results

| Run | Verdict |
|---|---|
| [PR #2](https://github.com/nandacode2003/redline-demo-shop/pull/2), shorter prompt, second push | blocked: retail-090 over its token limit, edit confirmed |
| Final test A, [PR #10](https://github.com/nandacode2003/redline-demo-shop/pull/10), confirmation removed on purpose | blocked, as expected, on retail-017 |
| Final test B, original prompt against itself with fresh chats | blocked on retail-044, **expected pass** |

Both final tests were planned in [TEST_PLAN.md](TEST_PLAN.md) before they ran,
and each ran once. PRs #2 and #10 stay open and unmerged on purpose.

## Known limits

- Test B's block is a false alarm: the agent misread a gift card balance in 3 of
  3 fresh chats, on a case the saved chats had passed 3 of 3.
- Test A ran out of its call limit: all 19 cases that ran made a change without a
  yes, but only one was repeated enough to block, and no edit was named.
- One demo shop and one agent model.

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
