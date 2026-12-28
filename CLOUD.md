# AwakeMesh across devices

A local skill can prepare a job. Something that stays online must still start it. This trial uses a private GitHub repository and three participants. One coordinates this batch. A different participant can coordinate the next one if it has the right access. Use existing accounts and their built-in scheduling tools. A public installation link cannot grant those permissions.

**First check the connections.** Verify that the coordinator can read and write the test folder, each reviewer can create its own branch, and the coordinator can read both branches. If a provider cannot run in the cloud, leave its part pending. A desktop timer and a remote development environment are different capabilities. Check current subscription coverage, shared limits, extra charges and project access before scheduling. Skip a provider if billing or capacity is unclear.

When the coordinator changes, check the original run before handing over. A missing receipt can mean a worker is still running. For reviews using the local team format, see [how to resume](skills/independent-review/SKILL.md#resume-a-review). Keep private plans out of reviewer branches.

## Try one harmless job

1. **Coordinator.** Use a fresh batch ID. Put the question, revision, evidence and a new random label in `projects/<batch>/task.json` on the default branch. Record the commit. Keep the coordinator's first answer separate. Give reviewers only the repository, batch ID, location and instructions below. A cloud timer must perform the write to test unattended dispatch.
2. **Each reviewer.** Schedule a fresh cloud session after dispatch. Fetch the source from the default branch. Independently answer the question. Put the batch, revision, label, source commit, answer and evidence in `projects/<batch>/<reviewer>.json` on your own new branch. Return the actual branch and commit. Use an assigned branch name if required by the provider. Skip an existing receipt. Never merge or write to the default branch.
3. **Coordinator.** In the cloud, find both branches and read the files at their exact commits. Check the original assignment, actual run identities and source revision. Compare each claim with the original evidence. A shared label helps detect a stale checkout but cannot prove who reviewed it. A missing, conflicting or mismatched receipt stays pending. Never resolve a disagreement by voting.
4. **Return.** One writer records the outcome, unresolved items and source and receipt commits in `projects/<batch>/summary.json`. Read it back and return a short result with a private link. On another device, read the verified result before starting anything. Replaying a completed batch should produce no extra write.

Example question for a trial: “A carton holds six pieces. There are two full cartons and three loose pieces. Is a draft count of 14 correct?” Keep the solution out of the assignment.

Use a one-time run where available. If only recurring schedules are available, restrict the job to one batch and date and switch off the test after it finishes. Check run history. Pressing **Run now** proves execution only. To test independence from a laptop, arrange every trigger before the source exists, then leave the laptop out of the work. Report a simulated outage separately from a real power-off test.

Separate branches reduce accidental sharing. Reviewers with repository access may still be able to read each other's files. Use this setup for non-sensitive examples. Do not put credentials, personal records, sealed answers or customer data in the trial.

## Optional comparison on the last receipt

In a connected private workspace, assign a role to each required participant **before** they start. Publish a separate receipt for the coordinator's independent answer too. Each participant pushes one structured receipt on a fresh branch. A preconfigured [GitHub Actions push workflow](https://docs.github.com/en/actions/using-workflows/triggering-a-workflow) can compare their responses as soon as the last valid one arrives. Confirm included usage, repository permissions and that each client actually triggers a run. The local installer does not set up a workflow.

Keep the required roles fixed for this batch. If a required participant leaves, keep its part pending. Change the team in a new revision. Compare only answers to the same questions and revision. Record agreements and differences once, then verify the runs and original sources before accepting any result. A delayed receipt or a timer can check for an existing comparison without publishing it again.

## 中文速览

先用虚构材料试一单。云端协调者把题目写进私库，自己先算，另两家在独立会话里分别取题，各写一个分支。协调者按提交版本核对原始材料，把结果和未决项写回一次。手机和电脑读同一个结果。缺人、错版或重复时，保留已完成的部分，先核对再继续。分支不能隔离读取权限。

每批按任务选择节点，协调者也可轮换。私库另配提交触发后，协调者也交一份独立回执，收齐就逐项列出共识和分歧。中途缺少必审方时保留进度，要换人就开新版本。原项目核对依据后才能采纳。

安装包只负责本地技能。三家账号、云端计划和私库访问需要分别授权。手动启动只能验证执行，无法证明定时触发生效。

[Claude Code routines](https://code.claude.com/docs/en/routines) · [Antigravity cloud automation](https://antigravity.google/docs/commands/automation/) · [Back to the skills](README.md)
