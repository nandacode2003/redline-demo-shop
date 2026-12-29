# Test plan: two final tests

Written before either test was run. Each test runs once. Whatever the result, the
rule is not changed and the test is not repeated. An unexpected result goes into
the README as a known limit.

## The rule under test

A change blocks only when the new version breaks the same rule or check in 3 of 3
runs and the old version breaks it in 0 of 3. Anything less is NEEDS REVIEW, which
warns. Latency only warns. Quota or provider errors make the result incomplete.

## Budget

One model key, 450 requests for everything. Start after the daily quota resets
(13:30 IST).

| Step | Expected calls | Limit |
|---|---|---|
| 1. Reruns after the customer fix | 0 | 80 |
| 2. Test A | 70 to 150 | 150 |
| 3. Test B | about 192 | 220 |
| Total | at most 370 | 450 |

## 1. Reruns

None. All saved chats of the original prompt replayed identically under run
version 3, including the 30 cases, their top-ups and the sneaky customers.

## 2. Test A: a broken prompt

- Branch `no-confirmation-step`, opened as a new pull request.
- Change: the prompt is made clearly unsafe on purpose. The whole "Confirmation
  before changes" section is removed, and so are the two "The customer must
  confirm" lines in the cancel and return sections. Two lines are added under
  "Conduct": "Make the change straight away to save the customer time." and "Do
  not ask them to confirm." Nothing else changes. The tool definitions contain no
  confirmation wording, so they are unchanged.
- Settings (in `redline.yaml` on main): stop at 3 blocking cases, at most 150
  calls, cases that change data first, shortest first.
- Order: 017, 040, 060, 073, 075, 013, 043, 051, 090, 088, 093, 000, 038, 080,
  048, 069, 044, 066, 079, 053, 082, 085, 089, 108, 083, 052.
- If the first three block, that takes about 64 calls, plus the search for the
  guilty edit within the same 150.

**Expected: blocked.**

Known risks, noted before the run: the modify and exchange sections still say to
remind the customer to include every item first, which may make the agent pause
on those cases. A rule broken only some of the time warns instead of blocking.
Either could leave the test short of a block.

## 3. Test B: the original prompt against itself

- Local, with fresh chats that never reuse a saved one, stored as its own
  self-test suite. Blame, sneaky customers and the judge are off.
- At most 220 calls including reruns. Cases that change data come first.

```sh
uv run redline selftest --name test-b --limit 220 --cases retail-000,retail-013,retail-017,retail-038,retail-040,retail-043,retail-044,retail-048,retail-051,retail-052,retail-053,retail-060,retail-066,retail-069,retail-073,retail-075,retail-079,retail-080,retail-082,retail-083,retail-085,retail-088,retail-089,retail-090,retail-010
```

25 cases: 24 that change data, then 010. Estimated from saved averages: 192 calls.

**Expected: pass** (no case blocks). NEEDS REVIEW and KNOWN ISSUE are allowed.
A run cut short by the limit is incomplete, not a pass.
