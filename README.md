# AwakeMesh

**English** · [简体中文](README.zh-CN.md) · [Español](docs/intro/es.md) · [日本語](docs/intro/ja.md) · [Français](docs/intro/fr.md)

> **One for all, all for one**<br>
> We built AwakeMesh with tools others shared. We share ours so you can use them, improve them and pass them on.

**Plan tasks across Codex, Claude Code and Gemini CLI using subscription limits.** AwakeMesh selects capable routes, keeps independent reviews separate and helps you resume unfinished work on another device. The repository and install name remain `quota-aware-dispatch`. Each of the three core skills works on its own. [AI Quota for Mac](#ai-quota-for-mac) is optional. Cloud connections, access and shared storage require separate setup. Your project still owns the final review.

[Download the current suite](https://github.com/TomFairMind/quota-aware-dispatch/archive/refs/heads/main.zip) · [Offline demo](demo.py) · [Share feedback](https://github.com/TomFairMind/quota-aware-dispatch/issues/new?template=skill-feedback.md) · [MIT](LICENSE)

## Would you rerun all three?

You switch laptops halfway through a stock check. Your saved plan contains replies from Codex and Claude. Gemini’s is missing. **Tap a scenario** to see what AwakeMesh would plan next. This example uses fictional replies and quotas.

<details>
<summary>① You don’t know whether Gemini started</summary>

**0 new reviews.** Keep both replies and check the original run. A blank chat can mean a late result. Retrying now could duplicate work.

</details>

<details>
<summary>② You confirmed Gemini never started</summary>

**1 new review planned for Gemini** if the current limits allow it. Codex and Claude keep their replies. With insufficient quota, the review waits.

</details>

<details>
<summary>③ Gemini’s reply arrives late</summary>

**0 new reviews.** Check the evidence. Two reviewers accepted 14, but the packing list says two boxes of six plus three loose units. That makes **15**. The person checking the source decides.

</details>

**Try it with your assistant** · “Use my saved AwakeMesh plan and current quota snapshot. Show me which reviews came back and what needs checking. Don’t launch anything.”

The new [review summary](skills/independent-review/SKILL.md#resume-a-review) uses `plan --resume … --brief`. Bring the saved plan with its updated replies to the new device. It doesn’t sync chats or query providers. [Run the offline example](#try-the-three-skills-together) with no account or API key.

## One list, different views

Try “Group my shopping by aisle. For work, just suggest changes.” Each person can keep their own view of a shared list. Opt in to learn from two clear corrections on different lists, or undo a change in plain language. Only the display order changes. [Examples and limits](skills/shared-handoff/preferences.md).

## Share one thing with another person

Try “Show a friend how I organize recipes. Let me preview it and keep my chats private.” Share a family list, a tip with a friend, one project review with a colleague or a public request for help. Each person stays independent. Confirm consent and pass one text card manually through a channel you already use. The recipient chooses what to adopt. [See examples and limits](skills/shared-handoff/people.md). Included in `shared-handoff`. [Chinese offline walkthrough](examples/people.zh-CN.html) (download and open in a browser).

## Give your assistant one link

> Install and test https://github.com/TomFairMind/quota-aware-dispatch for me. If my Mac is compatible, ask whether I’d like AI Quota too.

An assistant with file and terminal access can do the setup. A chat-only assistant can explain it.

**For the installing agent** — When the user asks to install, review the source and destination first. Extract the [ZIP](https://github.com/TomFairMind/quota-aware-dispatch/archive/refs/heads/main.zip) and run `python3 -B install.py --setup` from its root with Python 3.10+. Git is optional. This installs for the current user. It detects clients on PATH, shares `~/.agents/skills` between Codex and Gemini CLI, and uses `~/.claude/skills` for Claude Code. Conflicting files stop setup. For a project-only install, use an explicit destination below.

**Widget choice** — If the Mac meets the [requirements below](#ai-quota-for-mac) and AI Quota is missing, mention the unnotarized preview and ask once if the user has not decided. When installing on their behalf, use `--setup --with-ai-quota` for an explicit yes or `--setup --no-ai-quota` to skip. Project-only installs always skip the app.

Setup checks the copies and replays an offline example using the installed scripts. Check the three identifiers below in a fresh session. Use `/skills` in [Codex CLI](https://developers.openai.com/codex/skills/) or [Claude Code](https://code.claude.com/docs/en/commands) and `/skills list` in [Gemini CLI](https://geminicli.com/docs/cli/skills/). If any are missing, check the installation path and workspace trust before reinstalling. Report file verification, client discovery and cloud connectivity separately. Mark unverified steps as unknown. Leave project trust unchanged.

**Cloud access is separate.** Setup does not log in, read live quotas, dispatch work or enable billing. Cross-device handoffs require access to the same evidence revision. For already connected hosts, see the [cloud relay test](CLOUD.md).

| What would you ask your agent? | Skill and installation name | Result |
|---|---|---|
| Which tasks fit before my usage limits reset? | [AI Quota Planner](skills/quota-aware-dispatch/SKILL.md) · `quota-aware-dispatch` | A routing plan based on supplied quota snapshots, with holds and the next check |
| Two reviewers agree. Did the third find a real error? | [Independent AI Review](skills/independent-review/SKILL.md) · `independent-review` | Findings tied to evidence, missing reviewers and unresolved disagreements |
| What can the next session trust? | [Agent Memory & Handoff](skills/shared-handoff/SKILL.md) · `shared-handoff` | Accepted decisions with revision checks, or a blind packet that omits past answers |

## AI Quota for Mac

Want to see which subscription has room for your next task? [**AI Quota for Mac**](https://github.com/TomFairMind/ai-quota-mac) shows remaining percentages and reset times in the menu bar or on your desktop. It supports Codex, Claude Code, Gemini Apps and Antigravity. Each service needs its own setup. Gemini Apps uses an optional Chrome extension or imported readings. The percentages come from each service and do not indicate exact token counts.

- **Just the widget** — [Download the standalone app and see first-launch help](https://github.com/TomFairMind/ai-quota-mac#install-on-mac). No AwakeMesh skills required.
- **With AwakeMesh** — Run `python3 -B install.py --setup` and answer `y` when prompted on an Apple silicon Mac running macOS 13 or later. Press Return to skip. Unattended installs skip it by default.
- **Already installed** — Setup leaves existing copies alone. Open AI Quota from Applications, choose **gear → Try sample data**, then exit the sample and click **↻** to refresh your configured services.

The optional v0.1.2 preview is locally signed and has not been notarized by Apple. macOS may block the first launch. After verifying the skills, setup downloads the [standalone release](https://github.com/TomFairMind/ai-quota-mac/releases/tag/v0.1.2), checks its SHA-256 and app signature and places it in `~/Applications/AI Quota.app` only if you opt in. It does not open the app. If the download or verification fails, the skills stay installed.

To share a snapshot with the planner, use [Export fresh readings](https://github.com/TomFairMind/ai-quota-mac#optional-collaboration). Data exchange is manual. Exporting does not start work or authorize spending.

**Need to check a reading first?** [AI Quota & Reset Checker](skills/ai-quota-reset-monitor/SKILL.md) reads a supplied snapshot on any platform with Python. It flags stale readings and expiring credits. Copy its folder separately if needed. Automatic setup still installs the three core skills.

## Try the three skills together

Python 3.10+ and the standard library are enough. Download and unzip the current suite above or run these commands.

```sh
git clone https://github.com/TomFairMind/quota-aware-dispatch.git
cd quota-aware-dispatch
python3 -B demo.py
```

[The replay](demo.py) passes the planner's request to the review step and records the resulting proposal in memory. The quota readings and reviewer replies are fictional. No credentials, model calls or network access are needed for the replay.

| Step | What to look for |
|---|---|
| Hold | With 1% left in Gemini's short window, the group waits. Zero reviews are assigned. Codex keeps **0.30** weekly percentage points available for this interval. |
| Ready | Restore the sample reading. The plan now sets aside **0.25** points for Codex, leaving **0.05**. Each reviewer gets the same evidence without earlier decisions. |
| Verify | Two replies leave a reviewer missing. All three still need a source check. Only the Claude sample flags the draft's **14**. The original rows give **2 × 6 + 3 = 15**. |
| Resume | The correction is a proposal. The older decision is marked stale. Replaying the same receipts makes no second proposal. |

The 0.25 points show a difference in planned reservations. Actual token use and cost savings are unmeasured. The helpers cannot read live account balances, verify reviewer identities or sync private chat histories.

## Install one skill or all three

From the checkout, choose **one** command. Replace `../my-project` with your project directory. You can also copy any complete folder from [skills/](skills/) by hand.

```sh
# All three
python3 install.py ../my-project/.agents/skills

# Or just one
python3 install.py ../my-project/.agents/skills quota-aware-dispatch
python3 install.py ../my-project/.agents/skills independent-review
python3 install.py ../my-project/.agents/skills shared-handoff
```

[Codex](https://developers.openai.com/codex/skills/) discovers project skills in `.agents/skills`. For [Claude Code](https://code.claude.com/docs/en/skills), use `.claude/skills`. [Gemini CLI](https://geminicli.com/docs/cli/skills/) also supports `.gemini/skills`. Use one location per host. The installer skips identical files and stops if a skill already exists with different files. The optional `team.py` workflow needs all three folders side by side. The examples and replay stay in the checkout.

### Try it in Codex

Install the three skills in this checkout with `python3 install.py .agents/skills` and open the checkout in Codex. Try this request.

> Use $quota-aware-dispatch to check examples/team.json at 2030-05-01T12:00:00Z. If all reviewers fit, use $shared-handoff to prepare a blind packet from examples/handoff.json. Then use $independent-review to compare the fictional receipts in examples/review.json. Show the disputed count and check it against the rows. Keep the correction as a proposal. Work offline and do not start any real reviews.

For real work, the coordinator supplies readings, obtains independent responses through authorized channels and decides what to save. Keep private inputs outside this repository. If you try the example, [tell us where you got stuck](https://github.com/TomFairMind/quota-aware-dispatch/issues/new?template=skill-feedback.md) with synthetic data only.

## Run each skill alone

```sh
python3 skills/quota-aware-dispatch/scripts/dispatch.py examples/demo.json --at 2030-05-01T12:00:00Z
python3 skills/independent-review/scripts/review.py examples/review.json
python3 skills/shared-handoff/scripts/handoff.py blind examples/handoff.json
python3 skills/shared-handoff/scripts/handoff.py resume examples/handoff.json
```

The dispatch demo assigns three jobs and holds two. The review demo contains a minority finding. Only one reviewer flags that two boxes of six plus three loose units gives **15**, while the draft says **14**. The writer checks the rows before confirming the finding. The handoff demo excludes old entries from the blind packet and marks the old accepted entry as stale on resume.

## Run a complete review

These two commands use separate, prefilled examples. Run `demo.py` to pass the request from one step to the next.

```sh
team=skills/independent-review/scripts/team.py
python3 "$team" plan examples/handoff.json examples/team.json --at 2030-05-01T12:00:00Z
python3 "$team" finish examples/handoff.json examples/review.json
python3 -B -m unittest discover -s tests
```

1. **Plan.** Give exactly one job the ID `review`. Each allowed reviewer needs a matching cost map. The helper splits this job, keeping the other jobs and priorities. The example is `ready`. Swap in `examples/demo.json` to see `hold` for Gemini's exhausted session. A hold withholds the packet. Refresh the readings before retrying. Avoid launching a partial group.
2. **Review independently.** The fixed clock and filled receipts above are fictional. For real work omit `--at`, freeze the case and roster, and save the plan privately. Give each fresh reviewer **only** the checked `packet`. Keep the coordinator's first pass separate until all initial answers are in. Copy returned receipts to the plan's `request` object. Give a claim a stable ID and check it against the original. Record the basis for each decision.
3. **Finish.** Pass the filled request object as the second file. Compare the source, case, revision and roster with the saved plan. For custom rosters pass the same `--required a b c` on both commands. A missing reviewer or unresolved finding yields a null proposal. A completed review can confirm defects. A proposal by itself has no effect.
4. **Hand off.** Inspect the `proposal` object, then pass just that object as the entry to [handoff record](skills/shared-handoff/SKILL.md#record-one-decision). Only a separately verified, accepted entry can replace an earlier decision. Keep the review evidence available to authorized readers.

### Resume an interrupted review

Suppose two reviewers have returned and you switch devices. Save the original `ready` plan privately with those receipts in its `request`. Check the last worker in the original runner. Only if Gemini **never started**, use a fresh snapshot with any pending work accounted for and run

```sh
python3 "$team" plan case.json fresh.json --resume saved.json --unstarted gemini
python3 "$team" finish case.json filled-request.json --resume saved.json
```

Between these commands, check for `ready`, send just the blind packet to Gemini, and complete the request with the real reply and evidence checks. Unclear start status means wait. Once all receipts are present, `collected` means no more assignments are needed. [Detailed steps](skills/independent-review/SKILL.md#resume-a-review).

Keep the saved plan separate from the final request. With `--resume`, the helper checks the supplied question, evidence, revision and roster. At finish it also checks saved first passes. The host must verify identities, upstream files and actual run state. Start a new revision when a source changes. Keep private files outside the repository.

## Planning details

The standalone dispatch fixture makes these choices.

| Job | Decision | Why |
|---|---|---|
| reconcile | Claude | Only one authorized route at this priority |
| review | Claude | The available weekly budget covers this review after reconciliation |
| summary | Codex | Gemini's session has no spare capacity and Claude's interval allowance is tight |
| drawing | Hold | The specialist weekly allowance cannot cover the estimate |
| double-check | Hold | Already running |

For live input, use [the adapters and panel format](skills/quota-aware-dispatch/references/inputs.md). The skill reads Codex limits JSON and Antigravity usage JSON, and accepts structured readings from Claude and Gemini app panels. A host with access can collect those readings. The scripts themselves do not log in or scrape accounts.

1. Use current observations and confirmed subscription-only billing. Mark pending spend separately for each window.
2. Map each allowed route to all limits it consumes. Use one pool key wherever models share a limit.
3. Run the planner without `--at` for live work. Review the plan before dispatch through your own authorized workflow.

## What it protects

- **Shared budgets.** Assigning one task reduces capacity for every route using that pool.
- **Uncertain readings.** Missing limits, stale samples, unconfirmed billing and expired windows block affected routes. Declare all applicable limits in the input.
- **Reset boundaries.** Weekly pacing aims to leave 2%. A check triggered by an idle account does not grant a new spending interval. The tightest applicable window limits each route. A zero balance in two windows requires checking both resets. No automated credit redemption or paid fallback.
- **Privacy.** Use opaque IDs and synthetic examples. The planner never needs credentials or document contents. No background service, telemetry or persistent job state.

The unit is a percentage point of one specific allowance. Providers define these differently. Estimates do not enforce a hard token budget. The plan is a snapshot, and concurrent activity can change it.

## Related work

See [eight source comparisons and their tests](SOURCES.md) for the changes to routing, resuming reviews and handling duplicate replies.

We compared [schmear's routing guide](https://github.com/kevin1chun/schmear/blob/main/docs/guide.md#routing), [quota-router's reservations](https://github.com/nikeru8/quota-router) and [tokensleft's consumption forecasts](https://github.com/tokensleft/tokensleft). The transferable ideas are time-to-reset pacing, reserving work before it appears in a reading, and comparing observed spend to a target. This implementation uses its own decision rules and has no runtime dependency on those projects.

We also drew on [model-crosscheck](https://github.com/SameerKhan/model-crosscheck/blob/master/plugins/crosscheck/crosscheck-shared/reviewing.md) for an independent first pass, [review-council](https://github.com/deployhq/review-council/blob/main/rules/orchestration.md) for separating impact from verification, and [repo-memory](https://github.com/evgstrk/repo-context-skills/blob/main/skills/repo-memory/SKILL.md) and [repo-relay](https://github.com/evgstrk/repo-context-skills/blob/main/skills/repo-relay/SKILL.md) for retaining replaced decisions and separating proposals from accepted work. The skills use original code and examples.

[MIT license](LICENSE)
