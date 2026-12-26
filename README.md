# Quota-aware dispatch

**Plan useful work before subscription quotas reset.** A portable agent skill and a small offline planner for Codex, Claude and Gemini. One JSON snapshot in, one prioritized batch out.

[中文说明](README.zh-CN.md) · [Skill](skills/quota-aware-dispatch/SKILL.md) · [Input format and decisions](skills/quota-aware-dispatch/references/inputs.md) · [Example](examples/demo.json)

A reviewer has a full weekly allowance but almost no room left in the current session. A second reviewer shares a weekly limit with a specialist. Which jobs can safely start? This skill checks every applicable limit, accounts for work already in flight, and explains each hold.

## Try it offline

Python 3.10 or newer. No API keys, package installation or live account needed.

```sh
git clone https://github.com/tom19880509-star/quota-aware-dispatch.git
cd quota-aware-dispatch
python3 skills/quota-aware-dispatch/scripts/dispatch.py examples/demo.json --at 2030-05-01T12:00:00Z
python3 -m unittest discover -s tests
```

The example uses a fixed clock and fictional data. It assigns three jobs and holds two. The next check is in 30 minutes.

| Job | Decision | Why |
|---|---|---|
| reconcile | Claude | Only one authorized route at this priority |
| review | Claude | The available weekly budget covers this review after reconciliation |
| summary | Codex | Gemini's session has no spare capacity and Claude's interval allowance is tight |
| drawing | Hold | The specialist weekly allowance cannot cover the estimate |
| double-check | Hold | Already running |

## Use with an agent

Copy [the skill directory](skills/quota-aware-dispatch) into your agent's skills folder. For Codex, use `~/.codex/skills/quota-aware-dispatch` or a project's `.agents/skills/quota-aware-dispatch`. Preserve any existing local version. The two scripts can also run without an agent.

> Use $quota-aware-dispatch to plan the next review batch. Check the authorized usage panels and active jobs. Keep shared capacity for the pending review, show holds and the next check, and do not start jobs.

For live input, use [the adapters and panel format](skills/quota-aware-dispatch/references/inputs.md). The skill reads Codex limits JSON and Antigravity usage JSON, and accepts structured readings from Claude and Gemini app panels. A host with access can collect those readings. The scripts themselves do not log in or scrape accounts.

1. Use current observations and confirmed subscription-only billing. Mark pending spend separately for each window.
2. Map each allowed route to all limits it consumes. Use one pool key wherever models share a limit.
3. Run the planner without `--at` for live work. Review the plan before dispatch through your own authorized workflow.

## What it protects

- **Shared budgets.** Assigning one task reduces capacity for every route using that pool.
- **Uncertain readings.** Missing limits, stale samples, unconfirmed billing and expired windows block affected routes. Declare all applicable limits in the input.
- **Reset boundaries.** Weekly pacing aims to leave 2%. Short windows act as hard eligibility checks. No automated credit redemption or paid fallback.
- **Privacy.** Use opaque IDs and synthetic examples. The planner never needs credentials or document contents. No background service, telemetry or persistent job state.

The unit is a percentage point of one specific allowance. Providers define these differently. Estimates do not enforce a hard token budget. The plan is a snapshot, and concurrent activity can change it.

## Related work

We compared [schmear's routing guide](https://github.com/kevin1chun/schmear/blob/main/docs/guide.md#routing), [quota-router's reservations](https://github.com/nikeru8/quota-router) and [tokensleft's consumption forecasts](https://github.com/tokensleft/tokensleft). The transferable ideas are time-to-reset pacing, reserving work before it appears in a reading, and comparing observed spend to a target. This implementation uses its own decision rules and has no runtime dependency on those projects.

[MIT license](LICENSE)
