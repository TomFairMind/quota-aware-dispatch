# AwakeMesh · 萤络

[English](README.md) · **简体中文** · [Español](docs/intro/es.md) · [日本語](docs/intro/ja.md) · [Français](docs/intro/fr.md)

> **One for all, all for one**<br>
> 我为人人，人人为我。前人分享的开源工具帮我们做出了萤络。我们也把它开源，欢迎你拿去用、改进，再分享给更多人。

**按订阅余量和任务要求，给 Codex、Claude 和 Gemini 分工。** 三方独立复核，换设备时只接着做确认还没开始的部分。

仓库和安装名仍用 `quota-aware-dispatch`。三个本地技能支持 Codex、Claude Code 和 Gemini CLI，可选装 [Mac 版「AI 余量」](#ai-quota-for-mac)。云端协作需另配连接、权限和共享位置，结果由原项目验收。

[下载最新合集](https://github.com/TomFairMind/quota-aware-dispatch/archive/refs/heads/main.zip) · [额度输入格式](skills/quota-aware-dispatch/references/inputs.md) · [反馈试用体验](https://github.com/TomFairMind/quota-aware-dispatch/issues/new?template=skill-feedback.md) · [MIT 许可证](LICENSE)

## 换了电脑，三份审核只看到两份，要全部重做吗？

假设你在盘点库存。带到新电脑的计划里已有 Codex 和 Claude 的回复，还缺 Gemini。点开下面三种情况，看看各自该怎么做。示例数据和额度均为虚构。

<details>
<summary>① 不知道 Gemini 有没有开始</summary>

**暂不安排新审核。** 保留两份回复，先查原任务。空白可能是回复迟到，立即重试容易重复执行。

</details>

<details>
<summary>② 已确认 Gemini 从未启动</summary>

**额度足够时，只计划补 Gemini 这一份。** 另两份沿用，额度不足就等。

</details>

<details>
<summary>③ 迟到的回复收到了</summary>

**不再安排新审核。** 回到装箱单核对。两份回复认为是 14 件，原件写着两盒各 6 件，另有 3 件散装，实际合计 **15 件**。

</details>

**可以直接对助手说**「用我保存的萤络计划和最新额度，告诉我哪些审核已收到、哪些要查，先别启动任务。」

新电脑需能读取包含最新回复的原计划。[进度简报](skills/independent-review/SKILL.md#resume-a-review)使用 `plan --resume … --brief`，不会自动同步对话或查询账号。运行 `python3 -B demo.py` 可离线复现实例。

## 同一份清单，各看各的

对 AI 说「我买菜喜欢按区域看，工作的清单只给建议」。其他人仍用自己的排法。你也可以允许 AI 从你两次明确的调整中学习，随时说「改回去」。[看示例和使用范围](skills/shared-handoff/preferences.md)。

[手机预览](examples/my-list.zh-CN.png) · [离线试用](examples/people.zh-CN.html)（下载后用浏览器打开，点「我的习惯」）。

## 和别人分享一件事

对 AI 说「把我整理食谱的办法分享给朋友，先给我看，不带原聊天」。家人可以交换清单，同事可以复核指定项目，陌生人只用可公开的求助或答复。每人用自己的 AI，接收方自行决定是否采纳。双方在原有渠道核实意愿，手动传递一张文字卡片。功能包含在 `shared-handoff` 中。[看四个例子和使用方法](skills/shared-handoff/people.md) · [中文离线体验页](examples/people.zh-CN.html)（下载后用浏览器打开）。

## 把链接发给你的 AI

> 帮我安装并测试 https://github.com/TomFairMind/quota-aware-dispatch 如果我的 Mac 支持，问我是否也要安装「AI 余量」。

有文件和终端权限的助手可以代办安装。仅能聊天的助手可以讲解，不能改动你的设备。

**给安装助手**　用户明确要求安装时，先核对源码和目标环境。用 Python 3.10 或更新版本，在下载包解压后的根目录运行 `python3 -B install.py --setup`。无需 Git。该命令为当前用户安装，限于能从命令行找到的客户端。Codex 和 Gemini CLI 共用 `~/.agents/skills`，Claude Code 用 `~/.claude/skills`。已有不同内容会中止。只想在单个项目使用时，请用下方指定路径的方式。

**代装时如何选择**　如果 Mac [符合要求](#ai-quota-for-mac)、尚未安装小组件且用户还没表态，先说明预览版尚未经 Apple 公证，再问一次是否选装。明确同意才用 `--setup --with-ai-quota`，否则用 `--setup --no-ai-quota` 跳过。指定项目目录安装时始终跳过小组件。

安装器会核对文件并用已安装的副本运行离线样例。请助手另开会话，核对下表三个安装名。[Codex CLI](https://developers.openai.com/codex/skills/) 与 [Claude Code](https://code.claude.com/docs/en/commands) 用 `/skills`，[Gemini CLI](https://geminicli.com/docs/cli/skills/) 用 `/skills list`。有缺项先检查安装目录及项目信任状态，避免反复重装。分别报告文件、客户端识别和云端连接状态。无法验证的写明待核。请保留项目原有的信任设置。

**云端需要另行连接。** 安装不会登录账号、读取余额、派单或开通付费服务。跨设备续做需要双方都能读取同一版材料。已有授权的执行端可参考[云端接力测试](CLOUD.md)。

| 你想解决的问题 | 技能与安装名 | 输出 |
|---|---|---|
| 额度重置前还能安排哪些任务？ | [AI 额度规划](skills/quota-aware-dispatch/SKILL.md) · `quota-aware-dispatch` | 按提供的快照分配任务，列出暂缓原因和复查时间 |
| 两人同意，一人反对，谁有证据？ | [多 AI 独立复核](skills/independent-review/SKILL.md) · `independent-review` | 对照同一版材料，保留少数意见，标明缺席者和待核项 |
| 换个会话如何接着做？ | [项目记忆与交接](skills/shared-handoff/SKILL.md) · `shared-handoff` | 标出过期决定，或只交接盲审所需的原始材料 |

## AI Quota for Mac

想知道下一项任务用哪个 AI 还有余量？[**Mac 版「AI 余量」**](https://github.com/TomFairMind/ai-quota-mac/blob/main/README.zh-CN.md) 在菜单栏或桌面显示 Codex、Claude Code、Gemini 应用和 Antigravity 的剩余百分比及重置时间。各服务按需连接，Gemini 应用需选装 Chrome 扩展或导入读数。百分比来自服务商，无法换算成精确的 token 数。

- **只想看余量**　[独立下载及首次打开说明](https://github.com/TomFairMind/ai-quota-mac/blob/main/README.zh-CN.md#安装到-mac)。无需安装 AwakeMesh。
- **和 AwakeMesh 一起装**　在搭载 Apple 芯片、运行 macOS 13 或以上版本的 Mac 上运行 `python3 -B install.py --setup`，看到提示后输入 `y`。直接回车或无人值守时默认跳过。
- **已经装好**　安装器会保留已有应用。打开「AI Quota」，在齿轮菜单中试用示例数据，退出示例后点 **↻** 刷新已连接的服务。

小组件 [v0.1.2 预览版](https://github.com/TomFairMind/ai-quota-mac/releases/tag/v0.1.2) 只有本地签名，尚未经 Apple 公证，首次打开可能被系统拦截。只有你选择安装后，安装器才会在验证完三个技能后下载独立版，核对 SHA-256 和应用签名，放入 `~/Applications/AI Quota.app`，不会自动启动。下载或校验失败时，已装好的技能仍可用。

需要用这些读数分配任务时，点[导出最新余量](https://github.com/TomFairMind/ai-quota-mac/blob/main/README.zh-CN.md#可选的长期协作)把本地文件交给规划工具。读数不会自动同步，导出也不会启动任务或授权付费。

**想先核对余量？** [AI 余量与重置核对](skills/ai-quota-reset-monitor/SKILL.md) 可在装有 Python 的设备上读取你提供的额度数据，识别过期读数和临近到期的重置券。需要时单独复制该目录。自动安装仍只装三个核心技能。

## 一条命令试跑联动

需要 Python 3.10 或以上版本，无需第三方库。下载合集并解压后，在根目录运行 `python3 -B demo.py`。也可以从 GitHub 获取源码后直接试跑。

```sh
git clone https://github.com/TomFairMind/quota-aware-dispatch.git
cd quota-aware-dispatch
python3 -B demo.py
```

[联动演示](demo.py)会把计划中的复核请求交给下一步，再将核实后的提议写入内存。额度和回复均为虚构数据，演示不会联网、调用模型或写入真实项目。

| 步骤 | 可核对的结果 |
|---|---|
| 暂缓 | Gemini 短时额度剩 1%，整组分配 0 项。Codex 在本轮仍可用周额度的 **0.30 个百分点**。 |
| 就绪 | 恢复示例读数后，Codex 预留 **0.25 个百分点**，本轮还可用 **0.05**。每位复核者拿到同一份材料，看不到旧决定。 |
| 核实 | 收到两份意见时仍缺一人。三份到齐后，只有 Claude 的示例回复质疑草稿中的 **14 件**。核对原始清单可得 **2 × 6 + 3 = 15 件**。 |
| 交接 | 更正保留为提议，旧决定标明已过期。同一批回执再次输入时，不会重复提议。 |

这里的 0.25 个百分点是计划预留量的差异。实际节省多少 token 或费用尚未测量。脚本无法直接查账户余额、核实审核者身份或同步私人聊天。

## 单独安装或安装全部

在仓库根目录选择一条命令，把 `../my-project` 换成目标项目目录。也可手动复制 [skills/](skills/) 里的单个完整文件夹。

```sh
# 三个一起安装
python3 install.py ../my-project/.agents/skills

# 或者任选一个
python3 install.py ../my-project/.agents/skills quota-aware-dispatch
python3 install.py ../my-project/.agents/skills independent-review
python3 install.py ../my-project/.agents/skills shared-handoff
```

[Codex](https://developers.openai.com/codex/skills/) 使用项目里的 `.agents/skills`。[Claude Code](https://code.claude.com/docs/en/skills) 可将目标目录改成 `.claude/skills`，[Gemini CLI](https://geminicli.com/docs/cli/skills/) 可用 `.gemini/skills`。每个客户端选择一个位置即可。相同版本会跳过，发现不同文件会停止。联动脚本 `team.py` 需要三个技能目录并排放置。示例和演示脚本保留在原仓库中。

### 在 Codex 中试用

如果想在这个示例仓库里试用，先运行 `python3 install.py .agents/skills`，再用 Codex 打开仓库，给它下面这段话。

> 用 $quota-aware-dispatch 按 2030-05-01T12:00:00Z 读取 examples/team.json。如果三位复核者都有额度，用 $shared-handoff 从 examples/handoff.json 生成盲审材料，再用 $independent-review 核对 examples/review.json 里的虚构回复。请对照原始清单解释争议数字，把更正保留为提议。全程离线，不发起真实审核。

实际使用时，由本人或已授权的工具获取读数、组织独立复核并决定是否采纳。真实案例和账户资料请保存在仓库外。试用时遇到卡点，欢迎[用虚构案例反馈](https://github.com/TomFairMind/quota-aware-dispatch/issues/new?template=skill-feedback.md)。

## 分别试跑

```sh
python3 skills/quota-aware-dispatch/scripts/dispatch.py examples/demo.json --at 2030-05-01T12:00:00Z
python3 skills/independent-review/scripts/review.py examples/review.json
python3 skills/shared-handoff/scripts/handoff.py blind examples/handoff.json
python3 skills/shared-handoff/scripts/handoff.py resume examples/handoff.json
```

调度示例中五项任务分配三项、暂缓两项。复核示例展示上面的少算案例。盲审只输出问题、证据、案件编号和版本。恢复工作时，旧版本的决定会显示 `stale: true`，使用前需要按当前资料复查。

## 三个一起用

下面两条命令分别使用预填的示例。要让本轮生成的请求直接进入下一步，请运行 `demo.py`。

```sh
team=skills/independent-review/scripts/team.py
python3 "$team" plan examples/handoff.json examples/team.json --at 2030-05-01T12:00:00Z
python3 "$team" finish examples/handoff.json examples/review.json
python3 -B -m unittest discover -s tests
```

1. **安排复核。** 把三个技能放在同一目录下。额度快照中保留一个名为 `review` 的任务，按每位审核者列出所需的各项额度。示例返回 `ready`。把第一条命令中的 `team.json` 换成 `demo.json`，会看到 Gemini 短时额度不足，整组暂缓，暂不输出盲审材料。
2. **独立首审。** 固定时间和预填回执仅供演示。实际使用时去掉 `--at`，保存计划，固定版本和人员。只将检查过的 `packet` 分别交给没有历史答案的审核者。协调者先独立记录自己的判断，再读其他回复。将真实回执放入计划中的 `request`，按原始证据逐条核实并写明依据。
3. **核对结果。** 以填好的 `request` 对象作为 `finish` 的第二个文件。核对问题、证据、版本和原计划一致。自选人员时，两步都用同一组 `--required a b c`。少人或有未核实意见时，`proposal` 为空。已完成复核也可能意味着确认了错误。
4. **保留经验。** 检查建议后，可把 `proposal` 对象交给 [handoff record](skills/shared-handoff/SKILL.md#record-one-decision)。建议不会自动生效。只有经核实后另行采纳的新决定才能替代旧决定，旧记录仍然保留。

### 换设备后继续复核

例如两方已交卷，第三方没有回音。先保留原来的 `ready` 计划，把已核实的回执放进其中的 `request`。查原执行记录，确认 Gemini 从未启动后，才用新额度快照继续。

```sh
python3 "$team" plan case.json fresh.json --resume saved.json --unstarted gemini
```

若返回 `ready`，只把 `packet` 给 Gemini。保留原文件，将补齐回执并逐项核实的 `request` 单独存好，再执行

```sh
python3 "$team" finish case.json filled-request.json --resume saved.json
```

状态不明就等，不能凭超时重发。回执齐全时返回 `collected`，仍需核实意见。带 `--resume` 会比对问题、证据、版本和人员，收尾时还会核对已保存的首审意见。审核者身份、原文件与实际启动状态由原工作流确认。真实记录请放在仓库之外。

## 额度计算

- 支持 Codex 用量 JSON 和 Antigravity 的 Gemini Models 组。Claude 和 Gemini 应用可由获准查看面板的智能体或本人录入。网页版和技术端分开计量。
- 先留 1 至 10 个百分点，再按距周重置时间计算本轮可分配量，目标是周重置时留约 2%。每个额度窗口独立估算，不把不同百分比相加或换算成固定 token 数。
- 有效周刷新点越近，检查间隔从 4 小时逐步缩短到 15 分钟。读数失效、计费不清或任务状态不明时暂缓对应任务。
- 只输出计划。不会登录账号、读取凭据、启动后台任务、消费重置卡或触发付费。实际执行由你已有的授权工作流负责。请勿上传真实用量文件或私人资料。

- 同优先级下，每分完一单就重算剩余任务能去哪。用 `min_tier` 设置等级下限，用 `requires` 指定能力，例如听音频。缺能力的端即使模型等级更高也不会接单。
- `next_check` 表示下次检查时间。若 `budget_until` 更晚，提前检查时只核对原预算，不能重新发一份。多个额度同时用尽时，`exhausted_resets` 给出其中最晚的已知重置时间。缺读数时不推算，重置后重新核实。

[八个开源项目的取舍和测试](SOURCES.md) · [设计参考与来源](README.md#related-work) · [MIT 许可证](LICENSE)
