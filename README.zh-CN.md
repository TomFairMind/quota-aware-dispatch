# 按订阅余量动态分配 AI 任务

[English](README.md) · [技能入口](skills/quota-aware-dispatch/SKILL.md) · [输入格式与算法](skills/quota-aware-dispatch/references/inputs.md)

同一账号开了几个窗口，大家看到的都是同一份余额。这个技能把刚派出、尚未体现在用量面板里的工作先扣掉，再看剩下的额度能交给谁。它还会检查五小时、每周和特定模型的额度，防止某一个窗口提前用完。

## 一分钟试跑

使用 Python 3.10 或更高版本。样例完全离线，无需账号或 API 密钥。

```sh
git clone https://github.com/tom19880509-star/quota-aware-dispatch.git
cd quota-aware-dispatch
python3 skills/quota-aware-dispatch/scripts/dispatch.py examples/demo.json --at 2030-05-01T12:00:00Z
python3 -m unittest discover -s tests
```

示例有五项任务。Claude 先做只有它能做的对账，再接一项复核。Codex 接手摘要。专项额度不够的读图任务暂缓，已在运行的任务不重派。下一次检查在 30 分钟后。

## 日常使用

把 [quota-aware-dispatch 文件夹](skills/quota-aware-dispatch) 放入智能体的技能目录。Codex 个人目录可用 `~/.codex/skills/`，单个项目可用 `.agents/skills/`。已有同名版本时先核实，避免覆盖。

可以直接说“用 $quota-aware-dispatch 查各端实际余量和重置时间，给在途任务留够空间，按优先级列出下一批分工、暂缓原因和下次检查时间。先别启动任务。”

- 支持 Codex 用量 JSON 和 Antigravity 的 Gemini Models 组。Claude 和 Gemini 应用可由获准查看面板的智能体或本人录入。网页版和技术端分开计量。
- 先留 1 至 10 个百分点，再按距周重置时间计算本轮可分配量，目标是周重置时留约 2%。每个额度窗口独立估算，不把不同百分比相加或换算成固定 token 数。
- 有效周刷新点越近，检查间隔从 4 小时逐步缩短到 15 分钟。读数失效、计费不清或任务状态不明时暂缓对应任务。
- 只输出计划。不会登录账号、读取凭据、启动后台任务、消费重置卡或触发付费。实际执行由你已有的授权工作流负责。请勿上传真实用量文件或私人资料。

公开版不含私人配置。采用 [MIT 许可证](LICENSE)。
