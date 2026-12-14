# DSH-OPS 的 Meta-Kim 治理底座

结论：**老金那套 Meta-Kim 不能只当背景资料，要作为 DSH-OPS 的治理底座继续用；但也不另起一套群主管。**
DSH-OPS 的定位是：`taskctl` / 台账做硬状态机，Meta-Kim 做流程纪律，DSH 群只做传输通道。
这样既保住“一个真相源”，也不把上一版已经吸收的闸门丢掉。

来源基线：
- `D:\guli\projects\guli-factory\docs\OPERATIONS.md` 第五节（八闸门映射）。
- `DECISION_LOG.md` DEC-019（不做 `meta-kim-gate` 插件）、DEC-020（项目合同前置 + 独立复审）。
- 2026-11-25 的 Meta-Kim 复盘：当时只用了骨架，四条执行规则、并行/依赖、能力注册、工程纪律、Evolution、Dealing 仍未完全吸收。

## 一、已经吸收的，不再重做

| Meta-Kim | 现有落点 | 状态 |
|---|---|---|
| 追问强于猜测 | `create` 必填目标、不做的事、验收标准；缺字段拒绝建单 | 硬 |
| 计划强于冲动 | `--check` / `--criteria` 作为交付契约 | 硬 |
| 验证强于信任 | `verify` 9 项 + 换模型复审；`review.json` 必须 PASS | 硬 |
| Critical 目标合同 | `docs/projects/<project>/CONTRACT.md` 强制存在 | 硬 |
| Review / Meta-Review | `complete` 自检 + `taskctl review` 另一模型签 PASS/REJECT | 硬 |
| Verification | 证据路径 / sha256 / 命令输出 / 对账结果 | 硬 |
| Dealing 中途变更 | 禁止原单叠加；`cancel` 旧单 + 新 `task_id` | 硬（已有纪律） |
| Evolution 沉淀 | 决策日志 + 变更记录 + 失败 attempt 保留 | 软 |

这八项是底线，DSH-OPS 的 Step 02 以后不能把它们降级成“提示词里写一句”。

## 二、上一版没吸收的，这次补进去

### 1. 四条铁律要变成入口动作

- **追问强于猜测**：项目合同缺“目标 / 不做 / 验收”时，不允许建单；问题卡必须能回到原 Bot/群回答。
- **搜索强于假设**：建单前必须做一次查重，查历史任务、项目目录、决策日志；结果写入 `dedupeRef`，不能只靠人记得。
- **计划强于冲动**：标准单/重单必须有 `planRef`；计划里写清串行依赖、并行组、交付物、证据。
- **验证强于信任**：没有 `evidenceRefs` 的 `pass` 一律不成立；LLM 的“我做完了”不是证据。

### 2. 四条执行规则要进数据契约

- 纯问答可以绕过闸门；**只要改代码、出交付物，必须有 Owner**。
- 每个可执行任务必须有 `ownerAgent` / `assignedAgent`，禁止匿名执行。
- **能并行就并行**：任务必须声明 `dependsOn` 和 `parallelGroup`；没有依赖声明的，默认串行。
- **能力优先于角色名称**：派单前查能力注册表（provider、模型、工具、权限、实测状态），不是看 Bot 名字。

### 3. 工程纪律四条要写进合同和检查项

- 想清再写：先有方案/计划，再动文件。
- 简单至上：没有要求的抽象、配置、依赖一律不加。
- 只改该改的：不顺手重构、不乱动格式、不扩大 diff。
- 目标驱动：每个任务都要有可观察的完成标准，不能只写“优化一下”。

### 4. 八闸门里的三个软项要半机器化

- **Fetch 能力盘点**：从“软”改成“派单前必须给出 `capabilityRef`；关键能力缺失就上报，不硬派”。
- **Thinking 规划**：标准单/重单必须有 `planRef`；规划里含依赖、并行组、交付契约；循环依赖直接判无效。
- **Evolution 沉淀**：`standard/heavy` 的 `verify` 通过后必须写 `lessons/<project>.md`，至少 3 条实质内容（踩坑、约束、下次前置检查）；否则不算闭环。

### 5. 群主管 / 审计 Bot 不启用，群只做传输

上一版做了一套 ds-bot Group Admin + Auditor 提示词，但没有启用。原因是：群主管一旦自己改状态，就会和 `taskctl` 形成两个调度源。
这次明确写死：

- 项目 = 群，但群不是项目管理系统。
- 群只负责消息、@、上下文和人工讨论；状态、审批、证据只在台账。
- 不设“群主管 Bot”改状态；如以后要排序/提醒，只做只读协调员，不改状态。
- 审计 Bot 的职责由 `taskctl review` 的独立复审模型承担，不另建一个群内 Auditor 真相源。

### 6. 轻/标准/重三档要成为字段，不是人的记忆

在 Step 02 的数据契约中增加 `weight`：

- `light`：单文件、一条文案、一次查询；只记 `complete`，不进复审和审批。
- `standard`：跨文件、带数据；必须初审 + 换模型复审。
- `heavy`：迁移、支付、权限、客户数据；走完整八闸门，先签合同。

`weight` 写入台账、看板和周复盘；轻活被临时升级要留事件。这样“小单不套全闸门”不再靠 Owner 每次判断。

### 7. Dealing 变更要重签合同

中途加需求、改范围、叫停，不能在原单上叠：

1. 旧单 `cancel`，标记 `supersededBy`；
2. 回到 Critical，重写/更新 `CONTRACT.md`；
3. 开新 `task_id`，重新声明依赖、并行组、验收和证据；
4. 旧成果冻结，不删除，作为失败/变更证据保留。

## 三、映射到 DSH-OPS 的步骤

| DSH-OPS 步骤 | 要承接的 Meta-Kim 内容 |
|---|---|
| Step 02 多项目/审批数据契约 | `projectId`、`taskId`、`weight`、`gateStatus`、`contractRef`、`planRef`、`dedupeRef`、`capabilityRef`、`dependsOn`、`parallelGroup`、`reviewRef`、`evidenceRefs` |
| Step 03 P0 原型升级 | 审批卡显示 `weight`、`contractRef`、`blockingSince`、`evidenceRefs`；没有合同/证据的项标红 |
| Step 04 群目标证据闸门 | 每个 stage 的 `pass` 聚合 task 级八闸门证据；缺 `review.json` 或 `lessons` 不算 pass |
| Step 06 GPT 审稿通道 | GPT 只做 pre-review，不做 Meta-Review 签字；官方 `codex-plan`，无工具，额度熔断 |
| Step 07 PRD 三遍分析 | GPT 输出候选发现；每条带原文依据、严重度、待确认问题、建议验收；不能直接生成合同 |
| Step 08 交叉复核与 Owner 裁决 | DeepSeek/MiniMax 交叉复核；Owner 才写 `OWNER_APPROVED`；GPT 不是裁决者 |

## 四、GPT 的受控位置

用户已确认 GPT 额度恢复，可以让 GPT 协助。这里的“协助”不等于把 GPT 变成第二套闸门：

- **可以做**：PRD 审讯、边界/异常扫描、验收标准草案、对 Step 02 契约做候选问题发现。
- **不可以做**：签 `review.json` 的 PASS、替代 Meta-Review、替代 Owner、接触客户名单/价格/合同/密钥/完整源码。
- **通道**：只用已安装的 `dsh-chatgpt-plan` 官方 Sign in with ChatGPT（`codex-plan`），不抓 `chatgpt.com` 网页，不自动登录提交。
- **输出**：`gpt-pre-review.json` / `.md`，字段含 `finding_id`、`severity`、`evidence`、`question`、`acceptance`、`sourceSection`；标注“候选，不是验收证据”。
- **熔断**：周预算 10%（周额度降至 90%）停；429 / `LOCAL_AGENT_QUOTA` 停；不自动重试、不换账号、不绕限额。
- **配额**：GPT 预审只是“第三双眼睛”，最终 PASS 仍由另一个内部模型 + Owner 完成；写审同模型直接不通过。

## 五、验收口径

Step 02 的 schema 和样例至少满足：

- 每个 `PendingItem` 有 `projectId`、`taskId`、`kind`、`sourceBotId`、`status`、`gateStatus`、`evidenceRefs`。
- 每个任务能追到 `contractRef`、`planRef`、`dedupeRef`、`capabilityRef`。
- `weight` 三档可校验；`light` 不强制复审，`standard/heavy` 缺复审直接失败。
- `dependsOn` 无环；`parallelGroup` 可聚合；冲突有“证据优先 → 第三方交叉 → Owner 裁决”路径。
- 每个 `pass` 有 `review.json`（需复审的任务）或 `lessons`（Evolution 已沉淀）。
- GPT 预审文件存在时，只作为 `preReviewRef`，不计入 `reviewVerdict`。

这份文档是 DSH-OPS 的跨步骤约束；Step 02 先落字段，Step 04 再落 stage 闸门，Step 06 才接 GPT 预审。
