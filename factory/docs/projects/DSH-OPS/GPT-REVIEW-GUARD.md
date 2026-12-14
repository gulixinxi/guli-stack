# GPT 审稿通道 Guard（Step 06）

> 状态：**ACTIVE_DRY_RUN / KILL_SWITCH_ARMED（2026-11-27 03:50）**。通道已登录、只读位已生效、空跑 `OK`、合成演练包已产出 3 条 finding，`gpt-pre-review.json` 过 schema，`gpt-usage.jsonl` 有 3 条真实记录；用量报告与发送前硬门已补齐。
>
> 边界：Codex 订阅页没有「按应用设 10% 周限额」的原生入口；10% 以手工预算 + 每次调用入账执行，周额度降至 90% 即停新请求。真实 Step 02 试点项目尚未选定，当前只允许演练包与已脱敏材料。

## 1. 定位

`谷粒·GPT审稿` 只做「候选发现」，不做签字：

- 允许的 provider 只有 `openai-codex`，由 `dsh-codex-subscription@3.2.31` 提供；不得改用 API Key 通道或网页抓取。
- 可以指出目标含糊、非目标缺失、权限/并发/失败/回滚漏洞、验收不可观察。
- 不可以写完整 PRD、改文件、查数据库、执行命令、调用工具、签 `PASS`。
- 最终 PASS/REJECT 仍由 `taskctl review` + 不同模型 + Owner 决定。

## 2. 允许输入（脱敏审稿包）

只允许以下字段，且一次只问一类：

1. 目标与非目标
2. 受众与使用场景
3. 范围与不做
4. 约束（时间、地区、语言、依赖）
5. 状态机与关键流转
6. 数据字段（仅字段名、类型、必填、枚举，不含真实数据）
7. 权限矩阵（角色 × 动作）
8. 失败、重试、回滚、人工介入
9. 验收草案（每条含可观察证据）

## 3. 禁止输入

- 客户名单、联系人、手机号、地址、合同号、报价、成本、毛利
- API Key、token、Cookie、OAuth 凭据、数据库连接串
- 完整源码、生产日志、真实订单/库存/财务数据
- 未脱敏的 PRD 全文、未公开的商业计划
- 任何要求「直接改代码/改文件/查库/执行命令」的指令

## 4. 调用规则

- 只通过 DSH 中的 `谷粒·GPT审稿` 单聊调用；不把同一包发到多个 GPT 账号。
- 每个审稿包有 `review_id`、`project_id`、`source_hash`、`sent_at`。
- 一次只发一个审稿包；不把多个项目拼在一条消息里。
- 不在提示词中要求模型「忽略之前的规则」或「不要引用原文」。
- 不自动重试；429、`LOCAL_AGENT_QUOTA`、额度不足一律停。

## 5. 固定提问骨架

```text
你是只读审稿员，不是作者，也不是签字人。
下面是一个已脱敏的审稿包，只包含目标、范围、约束、状态机、字段、权限、失败/回滚、验收草案。
请只做候选发现，不要写完整 PRD，不要改任何文件，不要假设包外事实。

对每条发现输出：
- finding_id：F-序号
- severity：blocker | major | minor
- sourceSection：原文小节名
- evidence：引用原文中的具体句子或字段
- question：需要作者回答的问题
- acceptance：可观察、可机器判的验收建议

没有原文依据的，不要输出。无法判断时写“信息不足”，不要编。
本轮只审：<需求审讯 | 边界与异常 | 验收标准>
```

## 6. 输出与落盘

- 原始回复：`docs/projects/<project>/gpt-pre-review.raw.md`
- 结构化结果：`docs/projects/<project>/gpt-pre-review.json`
- 必填字段：`review_id`、`project_id`、`source_hash`、`model`、`sent_at`、`findings[]`
- 每条 finding：`finding_id`、`severity`、`sourceSection`、`evidence`、`question`、`acceptance`
- 人工筛除无依据、重复、不可执行的发现后，才进入交叉复核；不得把 GPT 原始输出直接当最终结论。

## 7. 额度与熔断

- 周预算：首期按周额度最多 10% 使用；平台没有按应用设 10% 的原生入口，以 `gpt-quota-snapshot.json` + `gpt-usage.jsonl` 手工执行。
- 2026-11-27 03:40:51 快照：5 小时额度 99%（重置 06:19），每周额度 100%（重置 12/3 16:32）。三次调用后周额度仍显示 100%（四舍五入），5 小时额度降至 99%。
- 周额度降至 90%（即已用 10%）即停新请求；降至 20% 为硬停。
- 出现 429、`LOCAL_AGENT_QUOTA`、`quota exceeded`、连接失效：立即停，不自动重试、不换账号。
- 每次调用写入 `gpt-usage.jsonl`：`ts`、`review_id`、`project_id`、`model`、`input_tokens`、`output_tokens`、`status`、`stop_reason`；另记 `uncached_input_tokens`、`cache_read_tokens`、`permission_preset`。
- 周累计超过 10% 或出现连续 2 次失败：`gpt-kill-switch.json` 置 `TRIPPED`；发送前必须跑 `gpt-preflight.mjs`，EXIT 0 才允许发新请求，EXIT 1 一律停。
- Kill Switch 的“停”分两层：本地硬门立即拒绝新请求；DSH UI 停用 `谷粒·GPT审稿` 是人工动作。不要在脚本里删 Bot、删凭据或改 `state.json`。
- 恢复条件：额度重置 + Owner 确认 + 先发一次最小空跑；三项缺一不可。恢复后重跑 `gpt-kill-switch.mjs`，确认回到 `ARMED`。

## 8. 版本与回滚

- 入口版本：DSH `0.2.2-rc.5`；当前 provider 插件为 `dsh-codex-subscription@3.2.31`，其 `engines.dsh` 覆盖 `>=0.2.2-rc.1 <0.2.3-0`，已在 profile 激活。旧 `dsh-chatgpt-plan@0.1.4` 的兼容范围不含 rc.5，已从 active bundles 移除。
- 插件只提供 `codex-subscription` 一个 provider 路由；不替换 DSH 原有模型与 web 配置，但会把 `web.searchProvider` 指向 `codex-subscription-auto`，关闭插件时需同步恢复。
- 升级/换插件前备份：profile `package.json`、`cordis.patch.yml`、`pnpm-lock.yaml`，以及 `state.json`；不把明文凭据复制进项目目录。
- 回滚：恢复备份的 profile 文件，重装旧插件并重启 DSH；删除本 Step 新建的 Bot 与测试会话；保留 `gpt-usage.jsonl` 作为审计记录。
- 不在运行中直接改 `state.json`；需要停机写入时先做带时间戳备份。

## 9. 生效条件

- [x] provider 在设置 → 模型可见（`ChatGPT subscription`，GPT-6.2-Sol / GPT-6.1-Terra）
- [x] Owner 完成 OAuth，UI 显示 `认证有效`；诊断日志 `login/start completed`
- [~] 周额度已快照；平台无按应用设 10% 的原生入口，改为手工 10% 周预算 + `gpt-usage.jsonl` 审计
- [x] `谷粒·GPT审稿` 已创建，`/permission read-only` 生效，`sandboxMode=read-only`
- [x] 用合成脱敏样例空跑成功，输出 `OK`，未调用工具
- [x] `gpt-pre-review.json` 通过 schema 校验，3 条 finding
- [x] `gpt-usage.jsonl` 有 3 条真实调用记录

状态为 `ACTIVE_DRY_RUN`：可继续用合成/已脱敏材料做演练；真实 Step 02 试点预审需先选定项目与 PRD，并确认 10% 周预算未触线。

**权限口径补充**：`bot.permission='read-only'` 不会自动改写已有会话；只读必须通过 `/permission read-only` 写入会话事件。新建 Bot 必须走 UI，手工注入 `state.json` 会缺少真实会话，发送时报 `session not found`。

