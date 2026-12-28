# QuantaOrbit across devices

A local skill can prepare a job. Something that stays online must still start it. This small trial uses a private GitHub repository, two independent reviewers and one coordinator. Use existing accounts and their built-in scheduling tools. A public installation link cannot grant those permissions.

**First check the connections.** Verify that the coordinator can read and write the test folder, each reviewer can create its own branch, and the coordinator can read both branches. If a provider cannot run in the cloud, leave its part pending. A desktop timer and a remote development environment are different capabilities. Check current subscription coverage, shared limits, extra charges and project access before scheduling. Skip a provider if billing or capacity is unclear.

## Try one harmless job

1. **Coordinator.** Use a fresh batch ID. Put the question, revision, evidence and a new random label in `projects/<batch>/task.json` on the default branch. Record the commit. Keep the coordinator's first answer separate. Give reviewers only the repository, batch ID, location and instructions below. A cloud timer must perform the write to test unattended dispatch.
2. **Each reviewer.** Schedule a fresh cloud session after dispatch. Fetch the source from the default branch. Independently answer the question. Put the batch, revision, label, source commit, answer and evidence in `projects/<batch>/<reviewer>.json` on your own new branch. Return the actual branch and commit. Use an assigned branch name if required by the provider. Skip an existing receipt. Never merge or write to the default branch.
3. **Coordinator.** In the cloud, find both branches and read the files at their exact commits. Check the original assignment, actual run identities and source revision. Compare each claim with the original evidence. A shared label helps detect a stale checkout but cannot prove who reviewed it. A missing, conflicting or mismatched receipt stays pending. Never resolve a disagreement by voting.
4. **Return.** One writer records the outcome, unresolved items and source and receipt commits in `projects/<batch>/summary.json`. Read it back and return a short result with a private link. On another device, read the verified result before starting anything. Replaying a completed batch should produce no extra write.

Example question for a trial: “A carton holds six pieces. There are two full cartons and three loose pieces. Is a draft count of 14 correct?” Keep the solution out of the assignment.

Use a one-time run where available. If only recurring schedules are available, restrict the job to one batch and date and switch off the test after it finishes. Check run history. Pressing **Run now** proves execution only. To test independence from a laptop, arrange every trigger before the source exists, then leave the laptop out of the work. Report a simulated outage separately from a real power-off test.

Separate branches reduce accidental sharing. Reviewers with repository access may still be able to read each other's files. Use this setup for non-sensitive examples. Do not put credentials, personal records, sealed answers or customer data in the trial.

## 中文速览

先用虚构材料试一单。云端协调者把题目写进私库，自己先算，另两家在独立会话里分别取题，各写一个分支。协调者按提交版本核对原始材料，把结果和未决项写回一次。手机和电脑读同一个结果。缺人、错版或重复时，保留已完成的部分，先核对再继续。分支不能隔离读取权限。

安装包只负责本地技能。三家账号、云端计划和私库访问需要分别授权。手动启动只能验证执行，无法证明定时触发生效。

[Claude Code routines](https://code.claude.com/docs/en/routines) · [Antigravity cloud automation](https://antigravity.google/docs/commands/automation/) · [Back to the skills](README.md)
