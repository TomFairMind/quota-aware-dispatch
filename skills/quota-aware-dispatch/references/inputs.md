# Snapshot format

Times must include a UTC offset or Z. Use the actual update time shown by the source, not the time a cached file was opened. The planner accepts readings up to 15 minutes old. Round ambiguous quota readings down when estimating capacity. Keep local data and snapshots out of version control.

## Acquire and normalize

The converter reads JSON from stdin. It never logs in, requests secrets, scrapes browser data or starts an agent. Its output is a fragment with a `pools` object. It leaves billing confirmation and pending consumption null by design. Merge fragments by unique local aliases. Check that no required window disappeared.

- **Codex** — use the host's approved account limits reader if available. Supply a minimal object with `rateLimitsByLimitId.codex.primary` and/or `secondary`. Each window has `windowDurationMins` (300 or 10080), `usedPercent` and `resetsAt` (Unix seconds). Position is not a reliable window label. Use `normalize.py codex`.
- **Antigravity** — on an existing authorized installation, read the Gemini Models group with the command below. The adapter expects `command.data.groups` and a unique group named `Gemini Models`. Its buckets carry `window` (5h or weekly), `remaining_fraction` (0 to 1) and `reset_time`. It ignores other model families.
- **Claude** — open the approved subscription usage view or the interactive `/usage` page in an already trusted workspace. Wait for the full view. Transcribe the used percentages, reset times and any specialist cap. Check extra usage separately.
- **Gemini app** — use the signed-in usage page, including its last update time, time zone and extra usage status. Transcribe `current` and `weekly` using the same field format as Claude. Keep the app and technical CLI as separate surfaces unless the provider confirms a shared pool. Avoid duplicate work across them.

```sh
# Run from this skill folder. This optional command contacts the installed provider.
captured=$(date -u +%Y-%m-%dT%H:%M:%SZ)
agy usage --json | python3 scripts/normalize.py agy --observed-at "$captured"

# Offline panel example. Use the actual times for live work.
python3 scripts/normalize.py claude --observed-at 2030-05-01T12:00:00Z <<'JSON'
{
  "5h": {"used_pct": 82, "reset_at": "2030-05-01T15:00:00Z"},
  "weekly": {"used_pct": 48, "reset_at": "2030-05-01T20:00:00Z"},
  "specialist_weekly": {"used_pct": 96, "reset_at": "2030-05-01T20:00:00Z"}
}
JSON
```

If a provider changes its format, stop and verify the mapping. Do not treat a parsing failure as free capacity. The normalizer deliberately does not extract credentials or infer the billing mode.

## Optional reset credits

Check the provider's own inventory at most daily unless the user asks. Use only confirmed scope, expiry and availability. If the user wants reminders, report a credit once within 72 hours of expiry using existing task history. Do not include credits in the budget or redeem them. A credit may affect only a specialist limit, change the reset date, or leave it unchanged. After any user-initiated reset, refresh each affected window and discard the old pace baseline. Leave unrelated windows alone.

## Compose the plan

A pool is one limit with a single reset. Give the same shared limit the same key on every route. A route must name all windows charged by its work, including the overall weekly cap of a specialist. A job may have multiple routes. Each route estimate must cover exactly its named pools. Only list a route when all required readings and permissions are available.

```json
{
  "pools": {
    "week": {
      "kind": "weekly",
      "remaining_pct": 82,
      "pending_pct": 0.5,
      "subscription_only": true,
      "observed_at": "2030-05-01T12:00:00Z",
      "reset_at": "2030-05-04T12:00:00Z"
    }
  },
  "routes": {"editor": ["week"]},
  "jobs": [
    {"id": "copy-check", "state": "ready", "priority": 5,
     "costs": {"editor": {"week": 0.3}}}
  ]
}
```

- `subscription_only` must be true on each pool. Verify paid overage is disabled or otherwise excluded. Unknown pending usage also blocks the pool. Set `pending_pct` to the unreflected estimate, not the full cost of every running job. If a 1-point job already used 0.6 points reflected in the current balance, reserve only the remaining 0.4 expected in this interval.
- `costs` uses **percentage points of each named limit**. A job expected to consume 0.3 weekly points and 2 session points needs both. Never add the two numbers. Zero cost is not a safe default. Do not put raw prompts, filenames, account identifiers or billing details in a plan.
- To estimate pace, supply an opaque `scope` label on the weekly pool and a `previous` object with the same scope, `observed_at`, `remaining_pct` and `reset_at`. Match account, surface and window. A changed reset, no reliable decrease or mismatched scope yields `baseline`. Remove prior samples after redemption, accounting corrections or a provider change. A shared-account delta cannot be attributed to one task.
- `priority` is an integer, higher first. Set `essential` to true only for actual essentials. It bypasses the high-speed optional-work hold and never overrides quota, freshness or billing.

## Decision rules

| Time until reset | Reserve in points | Weekly check interval |
|---|---:|---:|
| Over 48 h | 10 | 4 h |
| Over 24 h through 48 h | 7 | 2 h |
| Over 12 h through 24 h | 5 | 1 h |
| Over 4 h through 12 h | 3 | 30 min |
| Up to 4 h | 1 | 15 min |

The earliest valid weekly boundary shortens the check interval if necessary. For spending, use the earliest weekly boundary across routes offered for ready jobs that have readings above reserve and pending costs. A monitoring-only or exhausted window can prompt an early check without shrinking that batch. If `budget_until` is present, keep the same spending interval until then. Reconcile real spend and remaining commitments at each check. Never treat an early check as a fresh allocation. The planner is stateless. For independent batches with different spending intervals, submit separate snapshots only when they share no quota pools. Recheck at reset before budgeting again. With no valid weekly reading the fallback is four hours and no assignment. Short windows can block a job but do not accelerate weekly checks. Recheck a short window separately if it resets before launch.

For weekly limits, pace the amount above 2 points over the remaining hours, then take the smaller of that interval allowance and the amount above reserve. For short limits use the reserve cap alone. Subtract unreflected work once and floor at zero. This preserves the 2-point weekly target even in the final 1-point reserve band. The target is a planning preference, not a promise to exhaust capacity.

Compare observed weekly spend per hour to the previous target rate. Below 50% consider a larger useful batch, 50–80% add work, 80–110% hold steady, over 110% reduce, over 130% hold nonessential jobs. Exact 80% and 110% are steady. Other than the last hold, these are advisory.

Sort by priority. Within each priority, give the next slot to the job with the fewest currently viable routes, breaking ties in input order. Recompute after each assignment. For each job, reject any route that cannot cover all costs. Prefer the largest number of equivalent jobs affordable across all windows (the minimum of remaining budget divided by job cost per window), then the nearest weekly reset, then route name. Deduct every assigned cost immediately. This greedy planner cannot guarantee an optimal global schedule or enforce limits while work runs. Reconcile receipts and refresh before another batch.

## Optional capability floor

Set `"route_tiers":{"fast":1,"expert":2}` on the snapshot and `"min_tier":2` on a job to exclude fast and unclassified routes before ranking candidates. Use positive integers on a single scale for this batch. Set no floor to preserve the existing routing behavior. Narrow the cost map to a single route for an exact reviewer requirement. A tier never adds a route or grants new access.

Capabilities can differ at the same tier. Set `"route_capabilities":{"a":["text"],"b":["text","audio"]}` on the snapshot and `"requires":["text","audio"]` on the job. Every requested label must match exactly on a single route. Only declare features verified on the actual channel. This check is optional and applies alongside the tier and the job's approved cost map.

`next_check` controls planning cadence. Optional `exhausted_resets` gives the latest reset among zero-balance windows per route when all its readings are valid. A depleted planning allowance alone does not qualify. It is a reminder to verify fresh readings. It never grants permission to dispatch.

### When a fallback cannot do the job

A text-only route can be worth watching even when the task needs a drawing. Its approaching reset still brings the next balance check forward. It cannot shorten the qualified route’s budget period for this job. The same applies to a route below the required tier or without a complete positive cost estimate. A different ready job that can use the fallback makes its window relevant again. Always keep the original budget through early checks.

This ordering draws on the [AgentCompass routing gates](https://github.com/akiiwa-games/AgentCompass-Router/blob/main/docs/technical-reference.md) (MIT). The planner checks eligibility locally and never starts a model.
