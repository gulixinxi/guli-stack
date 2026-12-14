# DSH-OPS 项目隔离与群定位

适用范围：Step 02 多项目/审批数据契约；后续 Step 03–05 沿用，不另写第二套。

## 一、固定口径

- **项目 = 群**：一个项目一个 DSH 群，`projectId` 是项目编号，`groupId` 是 `session-*`。
- **群只做传输**：消息、@、讨论、人工拍板都在群里；项目的状态、审批、决策、证据只在台账。
- **不设改状态的群主管**：群主管/队长可以排序、催办、汇总，但不能写 `state.json`、不能改 `taskctl` 状态；状态唯一写者是 `taskctl`。
- **公共岗位 = 模板**：产品、供应链、零售、架构、验收是岗位模板；它们可以被多个项目复用，但项目事实不写进 Bot 个人记忆。
- **Bot 记忆只放方法**：例如“怎么做 MARC 校验”“怎么写采购单”；客户名、价格、合同号、库存数字不进 Bot 记忆。
- **项目事实只进 group memory**：目标合同、阶段、决策、审批、证据、经验沉淀归项目群。
- **团队记忆只放全局规则**：跨项目通用的模型分工、写审换模型、额度熔断、工具边界。

## 二、三层记忆

| 层 | 路径 | 放什么 | 不放什么 |
|---|---|---|---|
| Bot 私有 | `memory/bots/<botId>` | 方法、提示词、个人工作笔记 | 客户名、价格、合同号、项目库存、审批结论 |
| 群共享 | `memory/groups/<groupId>` | 项目合同、阶段、问题/审批/决策、证据索引、lessons | 别的项目事实、个人思考草稿、密钥 |
| 团队全局 | `memory/team` | 全局规则、模型分工、额度策略、工具边界 | 单个项目的客户/价格/合同 |

迁移规则：先把项目事实从 Bot 记忆搬到 group memory；写 journal；不删除原文件；迁移清单可追溯。

## 三、任务进场规则

每个任务进待确认中心前必须带：

- `projectId`：没有 `projectId` 的任务拒绝执行或回问，不进聚合。
- `groupId`：必须等于项目的群；不一致直接拒绝。
- `taskId`：同一任务的多条问题/审批共享一个 `taskId`。
- `weight`：`light` / `standard` / `heavy`，决定闸门档位。
- `gateStatus`：`not_started / running / waiting_review / verified / stopped`；和问题卡是否已回答分开，只有 `verified` 才要求 `reviewRef`。
- `sourceBotId`：谁提出的；审批卡必须能回到原 Bot/群。
- `answerEndpoint`：回答落点；不能只显示问题。
- `evidenceRefs`：已有证据；没有证据的 `pass` 不成立。
- Meta-Kim 依据：`standard/heavy` 还要有 `contractRef`、`planRef`、`dedupeRef`、`capabilityRef`；完成时还要 `reviewRef`。

## 四、审批与决策

- 待确认中心统一收 `question`、`approval`、`decision` 三类。
- `approval` 至少 2 个选项，必须有 `defaultOption` 或明确“无默认”；审批卡显示 `blockingSince`。
- 决策用 `decisionKey = <projectId>:<topic>:<scope>`；同一 `projectId + decisionKey` 只保留一条 active，重复项标 `supersededBy`。
- 审批/决策的 `answerEndpoint` 必须指回原群或原 Bot；不能把答案只留在待确认中心。
- Owner 才能写 `OWNER_APPROVED`；Bot、GPT、群主管都不能自称验收。

## 五、跨项目禁令

- 不把 A 项目的客户名单、价格、合同、库存写进 B 项目的群或 Bot 记忆。
- 公共岗位直接单聊只做方法咨询；项目事实一律回项目群。
- 一个群可以服务多个 `projectId` 时，一次只派一张单、只 @ 一个 Bot；本项目当前按“一项目一群”执行。
- 群里的讨论不自动成为决策；要进 `decisions` 表才生效。

## 六、校验与回滚

- 数据契约：`docs/projects/DSH-OPS/contracts/approval-center.schema.json`。
- 样例：`docs/projects/DSH-OPS/contracts/samples/approval-center.sample.json`。
- 校验：`node scripts/validate-approval-center.mjs`；标准/重单缺合同、规划、复审、证据会失败。
- 回滚：删除新增 schema/样例/脚本；不改 `state.json`；群与 Bot 不动。
- 迁移失败：按 journal 撤销；原文件保留，不覆盖。

## 七、和 Meta-Kim 的关系

Meta-Kim 的八闸门在 task 级执行，不改成群主管状态机：

- Critical 合同在 `docs/projects/<project>/CONTRACT.md`，不是群公告。
- Fetch 能力盘点用 `capabilityRef`，不是看 Bot 名字。
- Thinking 规划用 `planRef`，不是聊天里说“我计划一下”。
- Review / Meta-Review 用 `review.json`，不是群里回一句“过了”。
- Evolution 用 `lessons/<project>.md`，不是散落在聊天记录。
- Dealing 变更走 `cancel` 旧单 + 新 `taskId` + 重签合同，不在原单叠加。
