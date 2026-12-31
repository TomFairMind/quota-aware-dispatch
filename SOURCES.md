# AwakeMesh design references

These links pin the source and test examples we read. We implemented the ideas locally with the Python standard library. The upstream projects are neither bundled nor required. Testing covered AwakeMesh. We did not run the upstream suites.

| Project | License | Evidence | Decision |
|---|---|---|---|
| [AgentCompass-Router](https://github.com/akiiwa-games/AgentCompass-Router) | MIT | [Source](https://github.com/akiiwa-games/AgentCompass-Router/blob/ac8d849599b494d554470500337eeb9362ed4dce/skills/agent-compass/scripts/quota_economy.py#L369-L386) · [Test](https://github.com/akiiwa-games/AgentCompass-Router/blob/ac8d849599b494d554470500337eeb9362ed4dce/skills/agent-compass/scripts/test_five_axis_economy.py#L945-L969) | Keep monitoring-only clocks separate from the spending interval. Choose using the tightest quota window. We compare jobs affordable per window, so no dollar conversion is needed. |
| [aqua](https://github.com/vignesh07/aqua) | MIT | [Source](https://github.com/vignesh07/aqua/blob/33853f21ae69f46dcb3cb2a31a0e67e82f226ba9/src/aqua/db.py#L738-L803) · [Test](https://github.com/vignesh07/aqua/blob/33853f21ae69f46dcb3cb2a31a0e67e82f226ba9/tests/test_leader.py#L178-L220) | Check the handover against the saved case and roster. The cited test permits a claim with an older term and records it for audit. We retain one designated writer and require a run check before takeover. |
| [Codync](https://github.com/leepokai/Codync) | Apache-2.0 | [Source](https://github.com/leepokai/Codync/blob/d31bb8aad5a29d1ee41fd31c689a087a6d166ae1/host/src/agent/fallback/carry/ledger.rs#L138-L171) · [Test](https://github.com/leepokai/Codync/blob/d31bb8aad5a29d1ee41fd31c689a087a6d166ae1/host/src/agent/fallback/carry/ledger/tests.rs#L33-L71) | Carry forward completed work. Our evidence is a validated receipt. The planner skips the corresponding reviewer and leaves pending charges to the fresh snapshot. |
| [code-quorum](https://github.com/sdewell/code-quorum) | MIT | [Source](https://github.com/sdewell/code-quorum/blob/38bdf0f1bbbca5e72f6824c42ef11d35503aa328/skills/q-review/SKILL.md#L76-L92) · [Test](https://github.com/sdewell/code-quorum/blob/38bdf0f1bbbca5e72f6824c42ef11d35503aa328/tests/test_mcp_jobs.py#L137-L158) | Record the coordinator’s first pass before opening other answers. Finishing with a saved plan checks those receipts for changes. It cannot prove when someone read an answer. |
| [agent-orchestrator](https://github.com/willynikes2/agent-orchestrator) | MIT | [Source](https://github.com/willynikes2/agent-orchestrator/blob/abbd5530ece65139002d499a7ecf37479a5d548b/daniel.py#L531-L548) · [Test](https://github.com/willynikes2/agent-orchestrator/blob/abbd5530ece65139002d499a7ecf37479a5d548b/tests/test_agents.py#L358-L368) | Preserve role constraints when considering alternatives. Add an explicit capability check beside the existing tier check. Keep mandatory reviewers fixed. |
| [cli-continues](https://github.com/yigitkonur/cli-continues) | MIT | [Source](https://github.com/yigitkonur/cli-continues/blob/e486cd22a592d89d890cff056624647fbe9cbe80/src/utils/resume.ts#L132-L180) · [Test](https://github.com/yigitkonur/cli-continues/blob/e486cd22a592d89d890cff056624647fbe9cbe80/src/__tests__/resume-debug-prompt.test.ts#L71-L107) | Separate the private resumption record from what another worker sees. Use the existing four-field packet. Avoid writing a transcript into the project. |
| [CodexBar](https://github.com/steipete/CodexBar) | MIT | [Source](https://github.com/steipete/CodexBar/blob/4fe80b9893462a85ea3a472f76afdcba2d913a27/Sources/CodexBarCore/RateWindow+BindingCap.swift#L49-L65) · [Test](https://github.com/steipete/CodexBar/blob/4fe80b9893462a85ea3a472f76afdcba2d913a27/Tests/CodexBarTests/MenuCardBindingQuotaTests.swift#L183-L225) | Distinguish the next check from the latest reset among exhausted windows. Omit the latter when a required reading is uncertain. |
| [open-agent-router](https://github.com/kdenischenko/open-agent-router) | MIT | [Source](https://github.com/kdenischenko/open-agent-router/blob/50d240867ca34671a35acde1ee7f17125b463e44/src/agent_router/dispatcher.py#L1682-L1686) · [Test](https://github.com/kdenischenko/open-agent-router/blob/50d240867ca34671a35acde1ee7f17125b463e44/tests/test_dispatcher.py#L5336-L5344) | Treat uncertain progress conservatively. Only explicitly verified unstarted reviewers can be planned again. A partial write still needs reconciliation in the original runner. |

## Review progress

[Jack’s overview](https://x.com/Jackmudr/status/2138122641429217418) prompted a look at the [A2A task operations](https://a2a-protocol.org/latest/specification/#313-get-task) and [Phoenix spans](https://arize.com/docs/phoenix/tracing/concepts-tracing/what-are-traces). AwakeMesh keeps a status check separate from starting work and shows one line per reviewer. The summary reads the local plan and saved replies. We used the design ideas only. No protocol client, tracing service or upstream code was added.

## Reproduce the checks

Use Python 3.10 or newer from the repository root.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B demo.py
```

[Planner tests](tests/test_dispatch.py) cover competing routes, priority, capability requirements and resets. [Team tests](tests/test_team.py) cover interrupted reviews, changed evidence, altered first passes, duplicate replies and changed decisions. [Setup tests](tests/test_setup.py) exercise temporary installations and existing customizations.

## Sharing between people

[Syncthing folder types](https://docs.syncthing.net/users/foldertypes.html) informed the choice to handle outgoing and incoming consent independently. We also considered its [introducer feature](https://docs.syncthing.net/users/introducer.html). AwakeMesh does not add contacts through other contacts. We read the documentation only. No Syncthing code, synchronization or service is included.
