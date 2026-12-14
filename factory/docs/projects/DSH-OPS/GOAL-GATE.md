# 群目标阶段与证据闸门（GOAL-GATE）

- 项目：`LIBRETAIL`（图书馆配 + 零售）
- room：`session-668cef35-cde8-4d65-b64f-641ed8f3090b`（图书馆配·项目组）
- 目标：把 12 步蓝图压成 4 个可被 DSH `group_goal` 识别的阶段；stage 只聚合 task 证据，不用一句“阶段完成”代替。
- 依据：`PLAN-DSH-OPS-01.md` Step 04、`YUYU-DS-BOT-0.5.8-READING.md` 的 `group_goal` 机制、`META-KIM-FUSION.md` 的八闸门。

## 一、硬规则

1. 只有 `group_goal` 的 `active` 状态能 `pass`；`pass` 必须提交非空 `evidence`，最长 2000 字。
2. stage 的 `evidence` 必须覆盖该 stage 的每一条 `acceptance`；不能只写“已验收”。
3. `standard/heavy` task 必须能追到 `review.json`；`PASS` 才算闭环，`REJECT` 或文件缺失都不算。
4. `heavy` task 必须先有 `CONTRACT.md`，再走 Review/Meta-Review；合同缺失不得开工。
5. `Evolution` 在 `standard/heavy` 完成前至少 3 条实质沉淀；占位、TODO、空话不算。
6. 任务级证据在台账/`review.json`/测试输出里；stage 只做聚合和索引，不复制一套标准。
7. `projectId` 是硬字段；没有 `projectId` 的 task 不进本闸门。
8. 群只做传输；群主管不改状态；`group_goal` 只负责阶段与证据，不是第二套项目管理系统。

## 二、四个阶段

### G0 事实与基线

- 覆盖：蓝图 Step 01；DSH 协作层 Step 01–03 的冻结状态作为前置。
- 目标：先把“现在有什么、改坏了怎么回、Owner 决策是什么”钉死。
- acceptance（5 条）：
  1. `git status --short` 为空，`.env` 未被跟踪，`git rev-parse HEAD` 已记录。
  2. `BASELINE.md` 有表行数、`Book.stockQty` 汇总、采购单/到货单样本各 1 条。
  3. `CONTRACT.md` 已签，含 `projectId`、目标、不做、验收、回滚；D1–D4 每项有 `OPEN` 或 `CONFIRMED`。
  4. 全量备份路径、大小、sha256、恢复命令已记录；staging 恢复演练通过。
  5. 试点客户/门店状态为 `SET` 或 `UNSET`；`UNSET` 时 Step 07 不启动。
- evidence 类型：`command`（git/备份）、`file`（BASELINE/CONTRACT/决策单）、`review`（架构位只读）。
- 闸门深度：`LIB-G0-01` heavy；`LIB-G0-02` light；`LIB-G0-03` standard。

### G1 数据与库存底座

- 覆盖：蓝图 Step 03 测试基线、Step 04 模型/ADR、Step 05 库存迁移。
- 目标：把单字段库存切成“池 + 流水”，先双写对账，不切读。
- acceptance（5 条）：
  1. `npx prisma validate` 通过；`Organization / InventoryPool / StockMovement / InventoryBatch` 有唯一键、索引、审计字段。
  2. baseline migration 草稿已生成；未执行 reset，未改生产数据。
  3. `Book.stockQty` 回填为 `LEGACY` 池；回填条数 = 有库存 Book 数，余额差异 = 0。
  4. 到货样本双写：新 `StockMovement` 增量与旧 `stockQty` 增量一致；关闭 flag 后旧链路仍可用。
  5. `verify_invariants.sql` 全绿；`STEP-G1` 独立复审 `PASS`。
- evidence 类型：`file`（schema/ADR/SQL）、`command`（prisma/test/迁移）、`sql`（对账）、`review`。
- 闸门深度：`LIB-G1-01` heavy、`LIB-G1-02` heavy、`LIB-G1-03` standard。

### G2 馆配主链路

- 覆盖：蓝图 Step 06 MARC、Step 07 采购/批次/到货、Step 08 履约/应收。
- 目标：一条馆配订单能走完“下单→采购→到货→批次→加工→出库→应收”。
- acceptance（5 条）：
  1. 20 条 MARC 样本导入/导出可复现；缺字段样本不能标“可下发”。
  2. 一条馆配订单关联一个供应商采购单和到货单；批次号可追。
  3. 到货 2 本后 `LIB_BATCH` 余额 = 2，`RETAIL` 余额不变；缺 `batchNo` 被拒绝且给出下一步。
  4. 出库写 `OUT` 流水，带 `orderType=LIBRARY`、`batchId`、`refId`；批次余额 = 入库 - 出库。
  5. 应收草稿 = 订单行合计；验收位 `PASS` 带证据。
- evidence 类型：`file`（MARC 报告/追溯结果）、`sql`（批次余额/应收对账）、`command`（E2E）、`review`。
- 闸门深度：`LIB-G2-01` standard、`LIB-G2-02` heavy、`LIB-G2-03` heavy、`LIB-G2-04` standard。

### G3 零售与结算

- 覆盖：蓝图 Step 09 零售、Step 10 结算、Step 11 验收/试点、Step 12 切读。
- 目标：零售不串馆配池，结算能分账对平，切读可回滚。
- acceptance（5 条）：
  1. 同一 ISBN 的零售订单只动 `RETAIL` 池；`LIB_BATCH` 余额不变；退换回原池、原单。
  2. 订单行价格能追到 `price_rule_id` 或“手工价”标记；生效时间命中正确。
  3. 应收/应付/实收/退款四类分开；三类金额各自对平；差异生成 `VarianceDoc`。
  4. 五项验收 harness 全绿；试点 1 周无阻断差异；验收位 `PASS` 带证据。
  5. 切读前全量对账 0 差异或已开差异单；`INVENTORY_LEDGER_READ` 回滚演练通过。
- evidence 类型：`sql`（对账）、`file`（验收报告/运行手册）、`command`（E2E/回滚）、`review`。
- 闸门深度：`LIB-G3-01` standard、`LIB-G3-02` heavy、`LIB-G3-03` standard、`LIB-G3-04` heavy。

## 三、任务权重与八闸门

| 权重 | 最少闸门 | 合同 | 复审 | 适用 |
|---|---|---|---|---|
| `light` | Critical / Execution / Verification | 可无 | 免 | 单文件、一次查询、文案 |
| `standard` | 八闸门中的 Critical / Fetch / Thinking / Execution / Review / MetaReview / Verification / Evolution | 必须有 | 必须有 | 跨文件、带数据、会改状态 |
| `heavy` | 全部八闸门，逐项留证 | 必须先签 | 必须有，且写审不同模型 | 迁移、支付、权限、客户数据、切读 |

- `Critical`：目标、范围、不做、Owner、`projectId`、`taskId` 清楚。
- `Fetch`：`capabilityRef` + 执行器实测；关键能力缺失就上报。
- `Thinking`：`planRef` 有依赖、并行组、交付物、证据；循环依赖判无效。
- `Execution`：`run` / 实际文件变更；不允许匿名执行。
- `Review`：`complete` 自检 + 产物哈希。
- `MetaReview`：另一模型签 `PASS/REJECT`；写审同模型直接不通过。
- `Verification`：路径 / sha256 / 命令输出 / 对账结果；四项至少两项。
- `Evolution`：`lessons/<project>.md` 至少 3 条实质内容。

## 四、stage evidence 写法

`group_goal` 的 evidence 只有一段文本，建议按下面格式写，最多 2000 字：

```text
G1 通过：schema/迁移/双写/对账/复审
EV-01 type=file ref=docs/projects/LIBRETAIL/ADR-01.md sha256=<64位>
EV-02 type=command cmd="npx prisma validate" exit=0
EV-03 type=sql ref=scripts/verify_invariants.sql result="0 diff"
EV-04 type=review ref=evidence/LIB-G1-02/review.json verdict=PASS
```

规则：
- 每条 `acceptance` 至少一条 `EV-*`，编号连续。
- `file` 必须带路径；有 sha256 时写 64 位小写十六进制。
- `command` 必须带 `exit=0`；失败命令不能当通过证据。
- `sql` 必须带 `result`，写差异数或对账结果。
- `review` 必须带 `verdict=PASS`，且 `review.json` 可被另一模型读到。
- 只写“已完成/没问题/都过了”不算证据，脚本会退出 1。

## 五、任务映射

完整任务 ID、权重、合同/计划/复审/lessons 路径见 `goal-gate.tasks.json`。群 goal 的 task 文本必须以任务 ID 开头，例如：

```text
LIB-G0-01 冻结事实：Git 基线、备份校验、决策单和试点状态
```

脚本按这个前缀把 0.5.8 的 goal task 关联回台账；没有 ID 的 task 在 strict 模式下直接失败。

## 六、检查脚本

```powershell
node scripts/check-goal-evidence.mjs
node scripts/check-goal-evidence.mjs --strict
node scripts/check-goal-evidence.mjs --state C:\Users\Administrator\.dsh\bot\state.json --goal "图书馆配·项目组" --strict
node scripts/check-goal-evidence.mjs --fixture tests/fixtures/goal-gate/goal-empty-evidence.json --tasks tests/fixtures/goal-gate/tasks.json
```

退出码：0 通过；1 有阻断错误。

脚本检查：
- `drafting` 不检查 pass；`active/paused` 检查已 pass 的 stage；`complete` 还检查整体 evidence、summary、全部 stage 和 lessons。
- 已 pass 的 stage：`evidence` 非空；`evidence` 至少含 `path/file` + `sha256/command`（strict 模式）；stage 下所有 task 为 `done`。
- `standard/heavy` task 所在 stage pass 时，`reviewRef` 必须存在，文件存在且能读到 `PASS`。
- `standard/heavy` 存在时，`lessonsRef` 至少 3 条实质条目；`complete` 时强制检查，stage 阶段只警告。
- 任务 ID 必须能在 `goal-gate.tasks.json` 找到；找不到在 strict 模式失败。

## 七、验收对照

- [ ] 4 个阶段都有 3–5 条 acceptance 和 evidence 类型。
- [ ] 手动构造“无 evidence 的 pass”，脚本退出 1。
- [ ] 标准单缺 `review.json`，脚本退出 1；补齐 PASS 后退出 0。
- [ ] lessons 少于 3 条实质内容，脚本退出 1。
- [ ] 有 evidence 的 pass 退出 0。
- [ ] 项目群 UI 能看到阶段与当前状态。

## 八、回滚

- 文档/脚本/样例可直接删除。
- 已在群里创建 goal 时，只把 goal 标 `paused`，不删除历史；不覆盖 `pastGoals`。
- 不因回滚删除项目群、Bot、问题或已有证据。
