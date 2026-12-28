---
name: quota-aware-dispatch
description: Plan multi-agent tasks across Codex, Claude and Gemini from supplied subscription quotas, reset times and pending work. Use for shared limits, model routing and weekly or session budgets. 额度分配、重置前排程与任务暂缓。 Requires snapshots. Cannot fetch live token balances or launch jobs.
---

# AI Quota Planner

Produce one plan from observed limits. Keep the user's existing task runner and authorization boundaries. The bundled scripts use Python 3.10+ and the standard library. Paths below are relative to this skill.

## Observe

1. Check task receipts and real execution state. Exclude completed, paused, running, queued and unconfirmed work. Preserve deadlines and required reviewer roles. A successful submission alone does not prove execution.
2. Read only approved subscription usage displays. Use actual capture times and explicit UTC offsets. Keep each account, provider surface and reset window distinct. Never inspect credentials, switch accounts, redeem credits or enable paid usage. Stop an affected route on unknown billing, missing required limits or an elapsed reset. Re-read after resets.
3. Convert only quota fields with [the input guide](references/inputs.md). Confirm which short, weekly and specialist caps actually apply. A documented single weekly window is valid. If only the short window is known, show headroom and hold dispatch. Do not equate percentage points with tokens.
4. Set pending usage separately per window. Include only expected consumption before the next check that the reading has not reflected, including concurrent work, operator overhead and necessary reviews. Set zero only after checking. A fresh reading alone does not prove a job has settled.

## Plan and act

- Use opaque job IDs. Supply only authorized, capable routes for each job. Use `requires` with verified `route_capabilities` for specific inputs such as audio. Check the actual channel before relying on a model name. For mandatory independent reviews, plan separate jobs with their required routes and wait for all receipts. Keep data local if access limits preclude forwarding it.
- Estimate costs from comparable completed batches in each window's own units. If samples are weak, offer a small bounded pilot with an explicit conservative estimate. Hold work without such an estimate.
- Run `python3 scripts/dispatch.py snapshot.json`. Use `--at` only to replay a fixture. Inspect assigned jobs, held reasons, remaining budgets and next check. The planner neither runs jobs nor schedules checks.
- Prefer useful work within budget. Use the pace signal to expand or shrink the next batch. Do not burn quota on retries, artificial tasks, or work already assigned. Recheck active work and data freshness before dispatch. If `budget_until` is later than `next_check`, reconcile that same allocation at the earlier check. Keep the original baseline and do not open a second budget. An old plan is unsafe to replay.
- Execute only through an already permitted runner when the user authorized execution. Respect spending limits and any coordinator-wide stop rule. Hand each worker a bounded task, evidence scope, stop point and required receipt. Record actual starts, results and unresolved gaps in the existing workflow.
- Verify results against originals. If there is nothing actionable, keep routine monitoring quiet. Report concrete blockers, not routine polling. A reminder about an expiring credit is never permission to use it.

## Capability limits

When a job needs a minimum capability, set its positive integer `min_tier` and declare `route_tiers` on the snapshot. Higher numbers indicate greater capability for this task. Hold lower or unknown tiers even if they have spare quota. Without a minimum, the allowed cost routes suffice. These are operator assessments. Always check the returned model separately.
