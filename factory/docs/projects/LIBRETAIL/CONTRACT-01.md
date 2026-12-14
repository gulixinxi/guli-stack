# CONTRACT-01 · 图书馆配 + 零售 MVP（项目合同）

- 文档 ID：`CONTRACT-LIBRETAIL-01`
- 版本：`v0.1`
- 状态：**待 Owner 签，未生效**。本文件由架构位起草，Owner 逐条确认后才生效；本轮不代签、不锁口径。
- 日期：2026-11-27
- 项目：LIBRETAIL（图书馆配 + 零售，内部试点；不含客户现场数据）
- 事实基线：
  - `evidence/LIB-G0-01/A01/g0-facts.md`（G0 冻结事实，采样 2026-11-27 06:11）
  - `docs/projects/LIBRETAIL/PRD-PILOT-01.md`（v0.1，状态 DRAFT_FOR_GPT_REVIEW）
  - `docs/projects/LIBRETAIL/决策单-路线-01.md`（路线待 Owner 确认）
  - `docs/projects/LIBRETAIL/BLUEPRINT-01.md`
- 静态核对：`D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma`（647 行 / 31120 B，2026-11-27 06:13 读取）
- 闸门副本：同目录 `CONTRACT.md`（供 taskctl 闸门读取的摘要副本；两处冲突一律以本文件为准）

---

## 一、目标

在现有 `book-wholesale` 内以模块化单体方式长出图书馆配（Library Supply）能力，先跑通馆配主链路，后接零售；一条图书主数据、两个互不占用的库存池、订单类型驱动出库、结算分账可对。

本期完成定义（全部可机器核验，细则见第三节）：

1. 同一 ISBN 的馆配批次池（`LIB_BATCH`）与零售池（`RETAIL`）分开建账，任何一次扣减只命中一个池。
2. 馆配出库必须同时带 `batch_id` 与 `order_type=LIBRARY`，缺一即拒绝，且拒绝后不产生库存副作用。
3. 订单行 → 批次 → 到货单 → 库存流水 → 应收草稿能沿引用链追到同一笔业务，不串单。
4. MARC 只从主数据（`MarcRecord`）下发；字段不全时明确拒绝，不用零售字段临时拼。
5. 结算分三本账分别记：馆配应收、零售实收、供应商应付；差异落差异单，不静默改数。

试点口径：试点 **UNSET**（未选定馆配客户与零售门店），G1 起步前须由 Owner 置为 SET。

---

## 二、不做

- 不做独立商城前台、支付网关、物流轨迹对接、完整财务总账。
- 不做 SaaS 多租户计费；v1 是单运营主体、多组织，用 `org_id` 隔离。
- 不做零售全链路：本期不做零售订单、零售退换、会员价、促销价，只留数据边界与复用接口位。
- 不做多仓调拨；两池默认不互调，确需调拨另立调拨单（本期只留接口位）。
- 不做真实支付、发票开具、第三方书目源自动同步、MARC 在线编辑器。
- 不做生产数据迁移、生产回填、生产切读；只做迁移草稿与 staging 验证。
- 不做新系统：不另起 libretail 仓库，不引入微服务，不换技术栈。
- 不在本期改动 `book-wholesale` 既有采购主流程的对外行为（可加字段与加链路，不改旧语义）。
- 本轮（LIB-G0）不写业务代码、不建库、不改 `book-wholesale` 任何文件。

---

## 三、验收

### 3.1 本合同生效的验收（G0 出口，Owner 签字为准）

| 编号 | 验收项 | 判定方式 | 当前状态 |
|---|---|---|---|
| G0-1 | `book-wholesale` 有可回滚基线（快照或 Git，按 B1 决定） | 基线目录/仓库存在 + 文件清单 sha256 | 未满足（无 `.git`、无快照） |
| G0-2 | BASELINE 有表行数、库存汇总、采购/到货样本 | `BASELINE-01.md` 存在且数字带来源与采样时刻 | 待谷粒·产品 |
| G0-3 | 本合同已签、D1–D4 均有方向 | Owner 签署 + 第六节四项均有勾选 | 本文件待签 |
| G0-4 | 备份路径、sha256、恢复命令已记录 | 第四节命令可直接执行并留输出 | 部分（仅 DSH 配置有 sha256） |
| G0-5 | 试点 SET 或 UNSET | 显式记录 | UNSET |

### 3.2 G1–G3 的机器可核断言（源自 PRD §8，逐条对应本项目落地）

1. **库存不串**：同 ISBN 在 `LIB_BATCH` 与 `RETAIL` 各建一池；对两个池分别执行一次扣减，目标池按指定数量减少，另一池余额与流水条数均不变；每池 `balance_qty = SUM(StockMovement.qty_delta)`（按 `pool_id` 聚合，差异必须为 0）。
2. **批次强约束**：缺 `batch_id`、`order_type != LIBRARY`、批次与订单行分配不匹配、非 `LIB_BATCH` 池、错组织、错图书六类请求分别被业务校验拦截（约定错误码，非 4xx 泛判）；拒绝后库存流水条数、池余额、订单状态三项均不变。
3. **单据可追溯**：从一笔多行订单的指定订单行出发，逐跳定位到 `LibraryBatch`、`PurchaseReceipt`、`StockMovement`、`SettlementDraft`；同一 ISBN 的其他订单行记录不得被纳入；断链或错链时用例必须失败。
4. **MARC 可下发**：样例记录字段完整 → 生成 `MarcRecord(status=READY)` 且导出产物字段与主数据一致、`sha256` 按约定对象可复算；缺字段 → 标 `MARC_INCOMPLETE`、缺项清单可读、导出接口拒绝。书目源未确认前，样例结果只计“解析与拒绝规则可用”，不计“试点书目源可用”。
5. **应收可对平**：应收草稿金额 = 订单行数量 × 价格快照之和；对平与不对平两种样例分别留证；不对平时生成差异单，原订单金额前后值不变。
6. **权限隔离**：`ORG-LIB-001` 用户（含无显式授权的管理员）对 `ORG-RETAIL-001` 的订单与库存读写一律 403 并留审计；按批次、ISBN、流水的查询结果与汇总不含他组织数据。
7. **幂等**：同一 `idempotency_key` 的重复到货/出库请求只产生一次业务效果（一条流水、一次余额变化、一次状态推进），重放返回原结果；同键异内容明确报冲突，不静默沿用旧结果。
8. **迁移安全（仅 staging）**：回填后 `LEGACY` 池与旧 `Book.stockQty` 差异为 0（按 `book_id` 粒度逐条比对，不用总额抵消）；关闭双写开关后旧链路仍可读；中断与单边失败场景各自留故障与处置输出。

### 3.3 分账断言（结算分账落地后追加）

- 馆配应收、零售实收、供应商应付分别按 `org_id` 与单据类型入账，各自可按单据回溯。
- 差异必须落差异单，原单金额不被改写；结算不平时按订单与组织两个维度各出一份对账明细。

---

## 四、回滚

前置：Owner 先定 B1（目录快照 vs `git init`）。以下按“目录快照”方案写；若 B1 选 Git，第 4.1 条换成 `git reset --hard <baseline-commit> && git clean -fd`（不删未跟踪的 `.env`）。

**4.1 代码回滚（快照还原）**

```powershell
# 目标路径必须逐字核对后再执行；/MIR 会删除快照之后新增的文件
robocopy "D:\guli\backups\book-wholesale-<TS>" "D:\guli\projects\book-wholesale" /MIR /R:1 /W:1 /XJ /LOG:"D:\guli\backups\restore-<TS>.log"
```

**4.2 还原校验（比对快照清单）**

```powershell
Get-FileHash -Algorithm SHA256 "D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma"
# 与 D:\guli\backups\manifests\<TS>.csv 中同路径条目逐行比对，差异必须为 0
```

**4.3 结构回退（无 migrations，只能走 Prisma db push 路径）**

现状事实：`book-wholesale` 没有 `prisma/migrations` 目录，因此**不存在可回滚的 migration 记录**；结构变更只能靠“还原 schema.prisma + db push”。此命令会 DROP 新增表，**只在 staging 演练**，生产执行须 Owner 明确确认。

```powershell
cd D:\guli\projects\book-wholesale\book-server
npx prisma generate --schema prisma/schema.prisma
npx prisma db push --accept-data-loss --schema prisma/schema.prisma
```

**4.4 数据备份与恢复（客户端当前缺失，见第七节）**

```powershell
mysqldump -h <HOST> -P <PORT> -u <USER> -p --single-transaction --routines --triggers <DB> > "D:\guli\backups\db\<TS>\<DB>.sql"
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> < "D:\guli\backups\db\<TS>\<DB>.sql"
```

**4.5 快照与清单生成（B1 选快照方案时执行）**

```powershell
robocopy "D:\guli\projects\book-wholesale" "D:\guli\backups\book-wholesale-<TS>" /E /XJ /R:1 /W:1 /XD node_modules dist
Get-ChildItem -Recurse -File "D:\guli\backups\book-wholesale-<TS>" | Get-FileHash -Algorithm SHA256 | Export-Csv "D:\guli\backups\manifests\<TS>.csv"
```

**4.6 回滚纪律**

- 只回滚代码/配置与结构；**不做生产数据回填回退**，恢复数据前先另存当前数据。
- 审计事件与差异单一律保留，不随回滚删除。
- 回滚后必须重跑第三节的库存隔离、批次强约束、幂等三项断言，并留命令输出。
- 本项目不存在“回滚 migration”这一动作，任何文档、脚本、回复都不得这么写。

---

## 五、写集

单一写者，同一文件同一时刻只有一个写者；越界写入视为事故，须在群里报备。

| 角色 | 允许写 | 本轮禁止写 |
|---|---|---|
| 谷粒·架构（我） | `docs/projects/LIBRETAIL/CONTRACT-01.md`、`docs/projects/LIBRETAIL/CONTRACT.md`、`evidence/LIB-G0-03/**` | `book-wholesale/**`、`PRD-PILOT-01.md` |
| 谷粒·产品 | `docs/projects/LIBRETAIL/BASELINE-01.md`、需求卡 | `book-wholesale/**` |
| 谷粒·供应链 | 供应链口径文档（ISBN/MARC、批次、供应商、两池口径） | `book-wholesale/**` |
| 谷粒·零售 | 价格规则、零售订单/退换/发票边界文档 | `book-wholesale/**` |
| 谷粒·验收 | 只读判定报告（不改实现文件） | `book-wholesale/**`、合同与 PRD |
| 大鱼 | 台账、状态、派单 | 业务文件 |
| 全体 | — | `book-wholesale/book-server/src/**`、`book-server/prisma/schema.prisma`（G1 开工前须先指定主写者） |

补充约定：

- 架构位负责数据边界、订单类型、库存扣减、结算分账四项口径；产品价格与零售规则归零售位，批次与供应商口径归供应链位。
- 本文件与 `CONTRACT.md` 冲突时以本文件为准；`CONTRACT.md` 只作闸门摘要副本。
- 复审 `review.json` 由独立复审者产出（写审同模型不算复审；GPT 只做预审，不签 PASS）。本轮**不产出** `review.json`，待复审者到位后补。

---

## 六、D1–D4 方向与锁死代价

**四项均标「待 Owner 签」；本节只给方向假设与代价，不代拍、不锁口径。**

### D1 两池能否互调、以哪池记账

- 方向假设：**默认不互调**。确需调拨走独立调拨单，账随物走，调拨单同时带出库池与入库池。
- 锁死代价：若改为“允许直接互调”，`InventoryPool` 的唯一键与单据归属口径要重做，“库存不串”两项断言必须重写；若维持不互调，则馆配与零售互相借货在本期无路径，零售线（G3）遇跨池需求时只能等调拨单落地。
- 签死即生效的后果：池间互动的唯一入口是调拨单，本期只留接口位，不实现。

### D2 采购单是否已有 `order_type`、`batch_no` 字段

- 静态事实（已核，2026-11-27 06:13 读 `schema.prisma`）：`PurchaseOrder`（450–481 行）与 `PurchaseOrderItem`（559–584 行）**均无** `order_type`、`batch_no` 字段；现有链路是“采购计划 → 采购单 → 到货单 → 加 `Book.stockQty`”。生产库实际表结构是否一致**待核**（活库不通）。
- 方向假设：在 `PurchaseOrder` 增 `order_type`，批次号以新增字段或等价的“采购单—批次占位”关联表承载；不改旧采购流程语义。
- 锁死代价：若不改采购单、改为在馆配侧另建到货台账，则供应商对接与现有到货会出现两套并行的台账，验收需重定；若改，则 `schema.prisma` 变更 + 既有采购/到货链路回归成本，且 G1 需要一次结构变更评审。
- 未确认时：不把订单标为“已成功下采购单”，也不按 ISBN 猜目标批次或目标池；流程停在 `procuring` 之前。

### D3 ISBN/MARC 书目源、提供方、更新频率

- 静态事实（已核）：`book-server/src` 下无 marc / library / inventory-pool 模块，无书目源适配器。
- 方向假设：馆配先做书目源适配器骨架 + 20 条脱敏样例验证解析与拒绝规则；**未拿到可用来源前不宣称“MARC 可下发”**。
- 锁死代价：若先宣称可下发而来源未落地，PRD §8.4 的“MARC 可下发”判定必然不成立，并对外形成不可兑现承诺；若维持保守口径，馆配书目底稿的可交付范围被压窄，G2 主链路的下游（馆配出库带 MARC）排期要顺延。
- 未确认时：MARC 相关只做适配器骨架与样例验收，记为“样例就绪”，不记“试点可下发”。

### D4 馆配与零售是否同一开票主体

- 静态事实（已核）：现有模型无组织维度的开票信息；`Supplier` 有 `taxNo`，但那是供应商侧，与馆配/零售开票主体不是一回事。
- 方向假设：馆配应收与零售实收分两本账记，供应商应付单独一本；发票本期不做，只留口径位。
- 锁死代价：若为同一主体，可共用一套开票信息与结算主体，模型更简，但**三本账仍必须分开记**；若不是同一主体，`SettlementDraft` 需增加组织级开票信息字段，结算对象从“单据”扩展到“单据 + 开票主体”，G3 结算改造量上升。
- 未确认时：结算分账只按订单类型与 `org_id` 记三本账，不生成任何发票数据。

---

## 七、未核事项

| 编号 | 事项 | 影响 | 待谁 |
|---|---|---|---|
| U1 | B1：`book-wholesale` 无 Git，用目录快照还是 `git init` 建仓 | 决定第四节回滚形态与 G0-1 | Owner |
| U2 | B3：试点客户/门店是否确定 | G0-5 现记 UNSET；未 SET 则 Step 07 不启动 | Owner |
| U3 | B4：活库地址（`DATABASE_URL` 现指向 192.168.2.228:63307，本机 192.168.2.200，ping 与端口均不通） | 表行数、库存汇总、采购/到货样本全部 NOT_RUN | Owner |
| U4 | D1–D4 未签 | 第六节全部为假设 | Owner |
| U5 | 本机无 `mysql` / `mysqldump` 客户端 | 4.4 的备份与恢复命令当前无法实跑 | Owner 提供可用客户端或路径 |
| U6 | `book-admin` / `book-server` / `portal-web` 三处 `node_modules` 均不存在；本机无 prisma CLI | 4.3 的 `npx prisma` 与任何构建/测试在补装依赖前跑不了 | G1 前置 |
| U7 | `book-wholesale` 无测试配置 | G1 需先定测试与构建基线，否则 §3.2 的断言无处落地 | G1 前置 |
| U8 | 生产库真实表结构与 `schema.prisma` 是否一致（活库不通，无法比对） | D2 方向假设的成立前提 | U3 解决后可核 |
| U9 | 独立复审 `review.json` 尚未产出 | 合同签字链未闭合 | 复审者（写审同模型不算复审） |

未核项一律标「待定」，不猜、不用默认值代替事实。
