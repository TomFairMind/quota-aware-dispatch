---
name: ai-quota-reset-monitor
description: Check 5-hour and weekly usage limits from supplied Codex, Claude Code or Antigravity snapshots. Flag stale readings and expiring reset credits offline. 离线核对订阅余量与过期读数，不查账号、不设提醒。Use quota-aware-dispatch for task planning.
---

# AI Quota & Reset Checker

Use this guide for **what remains and when it resets**. Use the separate [quota planner](https://github.com/TomFairMind/quota-aware-dispatch) to decide which jobs fit.

## Try a live-format example offline

From this skill folder, pipe a fictional weekly snapshot to Python 3.10+.

```sh
python3 -B scripts/quota.py codex <<'JSON'
{"rateLimitsByLimitId":{"codex":{"primary":{"windowDurationMins":10080,"usedPercent":23,"resetsAt":"2099-01-06T10:00:00Z"}}}}
JSON
```

The result shows 77% weekly, with unknown five-hour limits and reset credits. The date is fictional. With no capture time, the example is marked `unverified` and must stay out of any spending decision. Compare each percentage only with its own limit. It cannot tell you the number of tokens left.

## Use an authorized reading

Send only quota fields to the script on standard input. Never send credentials. Keep products and accounts separate and do not pass entire transcripts or configuration files.

- `codex` reads the `codex` entry under `rateLimitsByLimitId`. Window lengths of 300 and 10080 minutes select the short and weekly limits in either order. `rateLimitResetCredits.availableCount` gives the count when present.
- `claude` reads the `five_hour` and `seven_day` entries under `rate_limits`, each with `used_percentage` and `resets_at`. Use `statusline` for a one-line display. Check specialist limits and paid-usage settings separately.
- `agy` reads a successful `agy usage --json` result for **Gemini Models** only. Gemini Apps has separate readings. Unknown bucket types are counted in `unsupported_windows` and excluded. Disabled buckets stay unavailable.

For a saved snapshot, supply the original top-level `observed_at` as Unix seconds or an ISO timestamp with offset. If it is missing, get a fresh observation. Omit it only for a direct live feed. A future timestamp or age over 15 minutes suppresses all balances. An elapsed reset invalidates its window. Missing data stays null and a confirmed zero stays zero. The script cannot verify account identity or billing.

## Check a credit once

Use `python3 -B scripts/quota.py review` with a single product’s data. For example, provide `{"cards":[{"key":"sample","available":true,"expires_at":"2031-05-04T10:00:00Z","sent":[72]}]}`. Replace the example with confirmed data. Use a local alias for each credit. The output lists the most urgent pending threshold, 72 or 24 hours. Retain delivered stages yourself. Expired and unavailable credits are skipped. An unconfirmed expiry cannot produce a deadline.

For comparisons, supply `previous` and `current` objects keyed by the same window names. Each reading needs `observed_at`, `remaining_pct` and `reset_at`. An undated, stale or future current observation goes to `unknown`. The previous sample must predate it. Missing or ambiguous credit availability goes to `unknown_availability` and cannot generate an alert. A changed reset, a confirmed reset, an increase or a change in `multiplier` starts a new baseline. Do not count announcements or saved credits as balance.

The [Claude usage-limit skill](https://github.com/Eiluviann/claude-usage-limit-skill/blob/main/SKILL.md) (MIT) is a reference for separating short and weekly reset decisions. This checker processes input locally without accessing provider credentials.
