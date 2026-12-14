@谷粒·验收
projectId=LIBRETAIL
任务：Step 08 交叉复核，只读，不改文件，不调用工具。事实全部在本消息内，不读取群记忆。

你是只读交叉复核员，不是作者，也不是签字人。
你不改 PRD、不改文件、不写代码、不查数据库、不调用工具、不签 PASS/REJECT。

# 输入 A：事实源 PRD（已脱敏，内部真实项目，不含客户现场数据）
```markdown
# 图书馆配 MVP 试点 PRD

- 文档 ID：`PRD-LIBRETAIL-PILOT-01`
- 版本：`v0.1`
- 状态：`DRAFT_FOR_GPT_REVIEW`
- 日期：2026-11-27
- 试点项目：`LIBRETAIL`（图书馆配 + 零售，内部真实项目；不含真实客户现场数据）
- 事实来源：`决策单-路线-01.md`、`BLUEPRINT-01.md`、`book-wholesale` 现状核对
- 脱敏声明：本文件只使用角色名、占位组织编码和字段名；不含客户真名、手机号、地址、合同价、密钥、生产数据。

## 1. 目标与非目标

### 1.1 目标

在现有 `book-wholesale` 上扩展出图书馆配 MVP，先跑通“馆配订单 → 采购/到货 → 批次入库 → 批次分配/出库 → 应收草稿”的主链路。v1 的成功标准不是页面齐全，而是以下四件事可机器核验：

1. 同一 ISBN 的馆配批次库存与零售库存分开建账，任何一次扣减只命中一个池。
2. 馆配出库必须带 `batch_id + order_type=LIBRARY`，缺一即拒绝。
3. 订单、批次、库存流水、应收草稿能通过 `ref_type + ref_id` 追到同一条单据链。
4. MARC 只从主数据下发；字段不完整时明确拒绝，不用零售字段临时拼。

### 1.2 非目标

- 不做独立商城前台、支付网关、物流轨迹对接、完整财务总账。
- 不做 SaaS 多租户计费；v1 是单运营主体、多组织。
- 不在本期做零售全链路；零售只保留数据边界和复用接口。
- 不复制一套新系统；在 `book-wholesale` 内做模块化单体。

## 2. 用户与场景

| 角色 | 使用场景 | 关键诉求 |
|---|---|---|
| 馆配运营 | 接图书馆客户订单，确认复本与批次 | 知道每一行书从哪个批次出、还差多少 |
| 采购员 | 由馆配订单生成采购需求 | 采购单能带订单类型和批次号，不混零售 |
| 仓库收货员 | 到货验收、按采购单入池 | 同一批到货能拆进馆配批次池，不串零售池 |
| 仓库出库员 | 按订单分配批次并出库 | 缺批次或批次余额不足时直接拦住 |
| 财务/结算员 | 生成馆配应收草稿 | 应收能回到订单行，差异有差异单 |
| 系统管理员 | 维护组织、角色、权限 | 组织和岗位边界清楚，操作有审计 |

试点边界：只选一个馆配组织 `ORG-LIB-001` 和一个零售组织 `ORG-RETAIL-001` 做数据隔离验证；不引入真实客户资料。

## 3. 范围与不做

### 3.1 本期做

1. `Organization`：组织与渠道边界，至少区分 `LIBRARY`、`RETAIL`。
2. `Book` 主数据沿用；新增 `MarcRecord` 保存原始 MARC、解析结果、来源、版本、`sha256`。
3. `InventoryPool`：按 `(book_id, org_id, pool_type, batch_id)` 建池；`pool_type` 至少 `LIB_BATCH`、`RETAIL`、`LEGACY`。
4. `StockMovement`：只追加流水，记录 `qty_delta`、`ref_type`、`ref_id`、`idempotency_key`、`actor`、`created_at`。
5. `LibraryBatch`：馆配批次号、采购单、到货单、供应商、到货时间、状态。
6. `SalesOrder` / `SalesOrderLine`：`channel=LIBRARY`，订单行带数量、折扣口径占位、批次分配结果；不复用采购单表。
7. 馆配主链路：订单确认 → 生成采购需求 → 到货验收 → 入 `LIB_BATCH` → 批次分配 → 出库 → 应收草稿。
8. 只读查询：按订单、批次、ISBN 查库存流水与余额。
9. 审计事件：库存、价格、订单状态变更都写 actor、时间、幂等键、来源。

### 3.2 本期不做

- 不做零售订单、零售退换、会员价、促销价。
- 不做多仓调拨；两池默认不互调。确需调拨时另立调拨单，本期只留接口位。
- 不做真实支付、发票开具、物流对接。
- 不做 MARC 在线编辑器和第三方书目源自动同步。
- 不做生产数据迁移和切读；只做迁移草稿与 staging 验证。

## 4. 业务约束与依赖

1. 技术栈沿用 NestJS 10、Prisma 5、MySQL 8、Vue 3、Element Plus；不引入微服务。
2. 库存真相是 `StockMovement + InventoryPool`；`Book.stockQty` 只作迁移期兼容快照。
3. 一份图书主数据；馆配批次池与零售池分开建账，互不占用。
4. 任何出库必须带订单类型和批次号；不能只按 ISBN 扣总数。
5. MARC 只从主数据下发；没有可用书目源时只做适配器骨架，不宣称“MARC 可下发”。
6. D1–D4 仍为待 Owner 确认项：两池是否互调、采购单是否已有订单类型/批次号、MARC 来源与更新频率、馆配与零售是否同一开票主体。本 PRD 不替 Owner 拍板。
7. 现有 `book-wholesale` 不是 Git 仓库、无 migrations；任何生产 migration、回填、切读都必须 Owner 明确确认。

## 5. 状态机与主链路

### 5.1 订单状态

`draft → confirmed → procuring → received → allocated → shipped → closed`

- `draft`：可编辑，不占库存。
- `confirmed`：锁定订单行与客户组织，可生成采购需求。
- `procuring`：采购单已下，等待到货。
- `received`：到货验收完成，批次入池。
- `allocated`：订单行已分配到具体 `batch_id`，占用对应批次库存。
- `shipped`：出库流水已写，批次余额已扣。
- `closed`：应收草稿已生成，允许结算。

取消规则：`confirmed` 之后取消必须走取消单，已占用批次先释放；`shipped` 之后不得直接取消，只能走退货流程。

### 5.2 库存流水

`inbound → available → allocated → outbound → returned(可选)`

- `inbound`：到货验收写入 `LIB_BATCH` 正数流水。
- `available`：池余额可分配；余额 = 流水累计。
- `allocated`：订单占用，写负向预占流水或独立占用表；本期要求能按订单释放。
- `outbound`：实际出库，写负数流水，必须带 `batch_id + order_type=LIBRARY`。
- `returned`：退货回原批次；需原订单、原批次、原池三项匹配。

### 5.3 主链路

1. 馆配运营创建 `SalesOrder(channel=LIBRARY, org_id=ORG-LIB-001)`。
2. 确认订单，按 ISBN/复本生成采购需求；采购单带 `order_type=LIBRARY` 和 `batch_no` 占位。
3. 仓库按采购单到货验收，生成 `LibraryBatch` 和 `StockMovement(inbound, LIB_BATCH)`。
4. 订单分配批次；分配失败（余额不足/批次缺失）则订单停在 `received`，不静默换批次。
5. 出库写负向流水；缺 `batch_id` 或 `order_type` 直接拒绝。
6. 生成应收草稿；金额只从订单行价格快照汇总，差异落差异单。

## 6. 数据、字段与权限

### 6.1 核心对象

- `Organization(id, name, channel, status)`
- `Book(id, isbn, title, author, publisher, edition, status)`
- `InventoryPool(id, book_id, org_id, pool_type, batch_id, balance_qty, version)`
- `StockMovement(id, pool_id, qty_delta, ref_type, ref_id, idempotency_key, actor, created_at)`
- `LibraryBatch(id, batch_no, purchase_order_id, receipt_id, supplier_id, received_at, status)`
- `SalesOrder(id, org_id, channel, status, customer_ref, created_at)`
- `SalesOrderLine(id, order_id, book_id, qty, price_snapshot, price_rule_id, batch_id)`
- `MarcRecord(id, book_id, source, version, raw_marc, parsed_json, sha256, status)`
- `SettlementDraft(id, order_id, receivable_amount, status, variance_ref)`

### 6.2 权限矩阵

| 动作 | 馆配运营 | 采购员 | 收货员 | 出库员 | 结算员 | 管理员 |
|---|---|---|---|---|---|---|
| 创建/确认馆配订单 | 写 | 读 | 读 | 读 | 读 | 读 |
| 生成采购需求 | 读 | 写 | 读 | 读 | 读 | 读 |
| 到货验收/建批次 | 读 | 读 | 写 | 读 | 读 | 读 |
| 批次分配 | 写 | 读 | 读 | 写 | 读 | 读 |
| 出库 | 读 | 读 | 读 | 写 | 读 | 读 |
| 应收草稿 | 读 | 读 | 读 | 读 | 写 | 读 |
| 组织/角色配置 | 读 | 读 | 读 | 读 | 读 | 写 |

权限按 `org_id + role` 判定；跨组织读写默认拒绝，管理员也不例外，必须有显式授权记录。

## 7. 失败、重试、回滚

| 失败 | 处理 | 可观察证据 |
|---|---|---|
| 同一到货单重复提交 | 以 `idempotency_key` 去重；重复请求返回原结果，不重复入池 | 第二次请求不新增 `StockMovement` |
| 批次余额不足 | 拒绝分配，订单停在 `received`，提示缺多少；不自动换批次 | 错误码 + 订单状态不变 |
| 出库缺 `batch_id` | 直接拒绝，写审计事件 | HTTP 4xx + 审计记录 |
| MARC 字段不完整 | 标记 `MARC_INCOMPLETE`，不生成可下发记录 | `MarcRecord.status` + 缺字段清单 |
| 应收与订单行不一致 | 落差异单，不改原单金额 | `SettlementDraft.variance_ref` |
| 迁移失败 | 回滚 migration，保留旧 `stockQty` 读路径 | 回滚命令输出 + 对账差异 0 |

回滚原则：只回滚代码/配置；恢复数据前先另存当前数据；不删除审计与差异单。

## 8. 验收草案

1. **库存不串**：同一 ISBN 在 `LIB_BATCH` 与 `RETAIL` 各建一池；零售出库后 `LIB_BATCH.balance_qty` 不变；SQL 断言两池余额分别等于各自流水合计。
2. **批次强约束**：缺 `batch_id` 或 `order_type != LIBRARY` 的馆配出库必须 4xx；合法请求成功，且余额 = 入 - 出。
3. **单据可追溯**：从 `SalesOrderLine` 能追到 `LibraryBatch`、`PurchaseReceipt`、`StockMovement`、`SettlementDraft`，每跳都有 `ref_type + ref_id`。
4. **MARC 可下发**：20 条样例中，字段完整的生成 `MarcRecord(status=READY)`；缺字段的标 `MARC_INCOMPLETE`，导出接口拒绝。
5. **应收可对平**：应收草稿 = 订单行数量 × 价格快照之和；不一致时生成差异单，原单金额不变。
6. **权限隔离**：`ORG-LIB-001` 用户不能读写 `ORG-RETAIL-001` 的订单与库存；跨组织请求返回 403 并留审计。
7. **幂等**：同一 `idempotency_key` 重复到货/出库请求，只产生一条流水。
8. **迁移安全**：staging 回填后 `LEGACY` 池与旧 `stockQty` 差异为 0；关闭双写开关后旧链路仍可读。

## 9. 待确认项

- D1 两池是否允许互调、以哪池记账。
- D2 现有采购单是否已有 `order_type`、`batch_no` 字段。
- D3 ISBN/MARC 书目源、提供方、更新频率。
- D4 馆配与零售是否同一开票主体。

```

# 输入 B：26 条候选发现（来自 openai-codex/gpt-6.2-sol 三遍审稿，未复核）
```json
[
  {
    "finding_id": "DEMAND-001",
    "severity": "major",
    "sourceSection": "§3.2 本期不做；§4.4 出库约束；§8.1 库存不串",
    "evidence": "本期不做零售订单，但验收要求“零售出库后 `LIB_BATCH.balance_qty` 不变”。同时，§4.4 要求“任何出库”带批次号，§1.1 则只对馆配出库明确这一要求。",
    "question": "零售出库验收走哪条现有或复用路径？批次号约束适用于所有出库，还是仅馆配出库？",
    "acceptance": "指明不依赖本期新增零售订单的验收入口及其字段要求；验证零售扣减只改变零售池。若只能用测试夹具写入流水，明确该用例只验证数据隔离，不把它作为零售出库链路已验证的证据。"
  },
  {
    "finding_id": "DEMAND-002",
    "severity": "major",
    "sourceSection": "§2 用户与场景；§4.6 待确认；§5.3 主链路；§9 D2",
    "evidence": "主链路要求采购单携带 `order_type=LIBRARY` 和 `batch_no` 占位，仓库再按采购单收货建批；D2 仍待确认现有采购单是否有这两个字段。",
    "question": "若现有采购单不支持这些字段，本期是否补齐，还是采用另一个明确的关联方式？采购阶段的批次占位如何关联到到货后生成的批次？",
    "acceptance": "明确采购到收货所依赖的字段或关联方式，并用一笔订单验证采购需求、采购单、收货单和实际入库批次能正确关联，不依赖未确认的字段能力。"
  },
  {
    "finding_id": "DEMAND-003",
    "severity": "major",
    "sourceSection": "§5.1 订单状态；§5.2 库存流水；§8.2 批次强约束",
    "evidence": "分配允许写负向预占流水，出库又写负向流水；同时规定池余额等于流水累计，验收要求最终余额等于入库减出库。当前未说明预占在出库时如何结转。",
    "question": "预占如何影响实物余额与可分配量？分配转出库时，怎样避免同一数量被扣两次？",
    "acceptance": "分别定义入库、分配、释放和出库后的实物余额与可分配量；同一数量分配后出库，实物只净扣一次；取消未出库订单后，可分配量恢复。"
  },
  {
    "finding_id": "DEMAND-004",
    "severity": "major",
    "sourceSection": "§4.5 MARC 依赖；§8.4 MARC 可下发；§9 D3",
    "evidence": "§4.5 规定没有可用书目源时只做适配器骨架，不宣称可下发；D3 仍待确认，而验收草案直接列出“MARC 可下发”，只给出样例条件。",
    "question": "20 条样例用于验证解析和拒绝规则，还是用于证明试点可下发？书目源未确认时，哪一项仍是发布门槛？",
    "acceptance": "分开定义样例验收和试点下发验收；样例覆盖完整与缺字段记录。只有确认试点可用来源，并验证从主数据到导出的链路后，才记为试点可下发。"
  },
  {
    "finding_id": "DEMAND-005",
    "severity": "minor",
    "sourceSection": "§2 用户与场景；§5.1 取消规则；§5.2 库存流水；§6.2 权限矩阵",
    "evidence": "确认后取消必须走取消单，出库后只能走退货流程，但 `returned` 标为可选；角色和权限矩阵均未列取消、释放占用或退货动作。",
    "question": "取消和退货哪些属于本期？纳入的动作由哪个角色执行，未纳入时订单停在哪、如何告知操作者？",
    "acceptance": "每个纳入动作都有执行角色、权限和预期状态；覆盖取消后释放占用与无权操作被拒绝。若退货不在本期，明确出库后退货请求的处理边界，不把未交付流程写成可用路径。"
  },
  {
    "finding_id": "DEMAND-006",
    "severity": "minor",
    "sourceSection": "§3.1 订单行；§5.3 应收草稿；§6.1 核心对象；§8.5 应收可对平",
    "evidence": "订单行的折扣口径仍是占位，但应收草稿只从 `price_snapshot` 汇总；文中未给出快照的输入来源、形成时点或缺失时的处理。",
    "question": "试点价格快照由哪个角色或系统、在什么节点提供？快照缺失时应阻断哪一步？",
    "acceptance": "用明确来源的脱敏样例验证价格快照的形成、锁定和应收计算；缺快照时不得用未确认的价格或默认金额生成草稿。"
  },
  {
    "finding_id": "DEMAND-007",
    "severity": "minor",
    "sourceSection": "§1.1 目标；§6.1 核心对象；§8.3 单据可追溯",
    "evidence": "验收要求从订单行到批次、到货单、库存流水和应收草稿“每跳都有 `ref_type + ref_id`”；核心对象清单仅在 `StockMovement` 明列该字段对，其他对象列的是各自的关联字段。",
    "question": "“每跳都有”是要求存储统一引用，还是允许用现有外键证明同一单据链？",
    "acceptance": "逐跳列出允许使用的关联键和查询结果；用一笔含多条订单行的样例证明能定位到正确批次、到货单、流水和应收草稿，不串到其他订单行。"
  },
  {
    "finding_id": "BOUNDARY-001",
    "severity": "major",
    "sourceSection": "§5.1 订单状态；§5.3 步骤 3–5；§6.1 `SalesOrderLine`",
    "evidence": "订单只有 `procuring → received → allocated`，未定义分批到货、分批分配的推进条件。分配失败后停在 `received`，但未说明能否继续收货并重试；订单行也只列了一个 `batch_id`。",
    "question": "部分到货后订单停在哪？同一行能否由多个批次补齐？余额不足后如何恢复？",
    "acceptance": "用“订 10 册、先到 6 册、再到 4 册”验证各步状态、批次归属和可出库数量。若不支持分批，明确拒绝条件和恢复入口；不得在未满足分配条件时推进到 `shipped`。"
  },
  {
    "finding_id": "BOUNDARY-002",
    "severity": "major",
    "sourceSection": "§5.1 取消规则；§5.2 `returned`；§6.2 权限矩阵",
    "evidence": "确认后取消须走取消单并释放占用，但状态机未定义取消后的状态或释放失败后的处理。出库后规定只能退货，`returned` 又标为可选；权限矩阵未列取消或退货。",
    "question": "取消在哪一步生效，失败后从哪里重试？退货若不在本期，出库后的退货请求如何处理？",
    "acceptance": "验证取消成功后不能再出库，重试不会重复释放，释放失败时不会显示取消已完成。若本期支持退货，明确操作权限并验证仅回原池；若不支持，明确拒绝且不改库存。"
  },
  {
    "finding_id": "BOUNDARY-003",
    "severity": "major",
    "sourceSection": "§3.1 `InventoryPool`；§5.2 `outbound`；§6.1 核心对象；§8.2 批次强约束",
    "evidence": "池键包含 `book_id + org_id + pool_type + batch_id`，但出库验收只覆盖缺 `batch_id` 或订单类型错误，未覆盖批次存在、却与订单行分配或库存池维度不匹配的情形。",
    "question": "出库时如何核对订单组织、订单行图书、已分配批次和 `LIB_BATCH` 目标池一致？",
    "acceptance": "用同一 ISBN 验证正确池出库成功；对错组织、错图书、非 `LIB_BATCH`、同组织同书但未分配的批次分别拒绝。拒绝时不写库存流水、不改任何池余额或订单状态。"
  },
  {
    "finding_id": "BOUNDARY-004",
    "severity": "major",
    "sourceSection": "§5.2 `available`／`allocated`／`outbound`；§7 批次余额不足；§8.2 批次强约束",
    "evidence": "预占可以写负向流水，出库也写负向流水；同时规定余额等于流水累计、出库后余额等于入库减出库。未定义预占结转口径，也未定义两个不同订单并发争用同一批次时的结果。",
    "question": "实物余额和可分配量分别如何计算？预占转出库或释放时如何避免重复扣减、重复释放和超分配？",
    "acceptance": "入库 10 册、预占 6 册时，可分配量为 4 册；出库后实物余额为 4 册，不再多扣 6 册。另验两个订单各抢 6 册时不超分配，失败请求不留下部分占用。"
  },
  {
    "finding_id": "BOUNDARY-005",
    "severity": "major",
    "sourceSection": "§3.1.8 只读查询；§6.1 核心对象；§6.2 权限矩阵；§8.6 权限隔离",
    "evidence": "跨组织默认拒绝已明确，管理员也不例外。验收只写订单与库存的跨组织读写，未说明按批次、ISBN 或单据引用查询时如何判定组织归属；`LibraryBatch` 和 `StockMovement` 也未直接列出 `org_id`。",
    "question": "各查询入口以哪条关联判定组织归属？关联缺失或不一致时如何处理？",
    "acceptance": "普通用户和无显式授权的管理员均不能通过批次、ISBN、流水或应收引用读到他组织记录；集合查询不混入他组织数据，明确指向他组织的请求返回 `403` 并留审计。归属无法确定时不返回业务数据。"
  },
  {
    "finding_id": "BOUNDARY-006",
    "severity": "major",
    "sourceSection": "§5.1 `received`／`shipped`；§7 重复到货；§8.7 幂等",
    "evidence": "重复到货要求返回原结果，验收仅检查流水条数；未定义幂等键作用域、同键不同内容、同一业务单据换键重试，也未说明入池或扣减后、状态保存前中断如何恢复。",
    "question": "哪些请求算同一次操作？如何保证流水、余额、单据状态和重试结果一致？",
    "acceptance": "覆盖同键同内容并发、同键不同内容、同一业务操作换键重试，以及流水写入与状态更新之间中断。重试后只保留一次业务效果；冲突请求明确返回，不静默沿用不相符的结果。"
  },
  {
    "finding_id": "BOUNDARY-007",
    "severity": "minor",
    "sourceSection": "§5.1 `closed`；§5.3 步骤 6；§7 应收差异；§8.5 应收可对平",
    "evidence": "`closed` 定义为已生成应收草稿、允许结算；差异路径只规定写差异单、不改原单，未注明有差异的草稿是否也能触发关单或结算。",
    "question": "有差异时订单和草稿各停在哪？重试生成草稿会复用原差异单，还是另开一张？",
    "acceptance": "分别验证对平与不对平时的订单状态、草稿状态和结算权限；差异路径保留原单金额，重复请求不产生重复草稿或差异单。"
  },
  {
    "finding_id": "BOUNDARY-008",
    "severity": "major",
    "sourceSection": "§3.2 迁移范围；§4.2、§4.7；§7 迁移失败及回滚原则；§8.8 迁移安全",
    "evidence": "失败表要求“回滚 migration”，总原则却写“只回滚代码/配置”。验收要求关闭双写后旧链路仍可读，但未定义已部分回填或两边写入不一致时保留哪边、如何对账。实际可执行的回滚动作信息不足。",
    "question": "staging 中哪些改动可回滚？部分回填或双写不一致后，如何恢复旧读路径并核对数据？",
    "acceptance": "在 staging 分别验证回填中断、双写单边失败和关闭双写。旧路径可读，未完成数据有明确处置，对账差异可定位且不被静默抹平；保留审计和差异单，不触发生产迁移或切读。"
  },
  {
    "finding_id": "BOUNDARY-009",
    "severity": "minor",
    "sourceSection": "§4.6；§5.1 `procuring`；§5.3 步骤 2–3；§9 D2",
    "evidence": "采购与收货路径要求采购单携带 `order_type`、`batch_no` 占位，但 D2 仍待确认现有采购单是否有这两个字段，主链路未给出不具备字段时的停止条件。",
    "question": "D2 未确认或字段不支持时，流程停在哪一步？已有采购结果但缺关联时如何处理？",
    "acceptance": "字段能力未确认且无已确认的替代关联时，流程明确阻断，不把订单标为已成功下采购单，也不按 ISBN 猜测目标批次或库存池。"
  },
  {
    "finding_id": "BOUNDARY-010",
    "severity": "minor",
    "sourceSection": "§4.5；§7 MARC 字段不完整；§8.4 MARC 可下发；§9 D3",
    "evidence": "无可用书目源时只做适配器骨架，但失败表只覆盖字段不完整；样例字段完整即可生成 `READY`，未区分样例就绪与试点来源未确认。",
    "question": "来源未确认或不可用时，系统的状态和导出行为是什么？如何区分样例 `READY` 与试点可下发？",
    "acceptance": "分别验收来源不可用、字段缺失、脱敏样例完整三种情形；前两种不生成可供试点下发的记录，样例就绪不计为试点下发能力。"
  },
  {
    "finding_id": "ACCEPTANCE-001",
    "severity": "major",
    "sourceSection": "§1.1.1 库存隔离目标；§3.2 本期不做；§8.1 库存不串",
    "evidence": "§8.1 只检查零售出库后馆配池不变，以及两池余额各自等于流水合计。即使零售扣减完全没发生，这两项断言也可能通过；馆配出库不影响零售池也未单列。本期可用的零售出库入口信息不足。",
    "question": "零售侧走现有出库路径，还是仅用测试夹具验证隔离？如何证明目标池确实扣了指定数量？",
    "acceptance": "对同一 ISBN 分别验证馆配和零售扣减；保留按池键查询的前后余额、预期扣减量和新增流水。每次只允许目标池按指定数量减少，其他池余额和流水不变。若零售侧只用夹具，证据只计为数据隔离，不计为零售出库链路已验证。"
  },
  {
    "finding_id": "ACCEPTANCE-002",
    "severity": "major",
    "sourceSection": "§1.1.2 批次强约束目标；§5.2 出库；§7 缺批次失败；§8.2 批次强约束",
    "evidence": "§8.2 以通用 `4xx` 判断拒绝，未区分业务校验与鉴权等其他失败，也未断言拒绝后没有库存副作用。§7 仅为缺 `batch_id` 明列审计证据。",
    "question": "缺批次、缺订单类型、订单类型错误、批次与订单行分配不匹配，各用什么证据证明是对应校验拦截？",
    "acceptance": "在其余前置条件均有效的情况下，逐项断言约定的业务错误；拒绝后库存流水、池余额、订单状态不变，缺批次用例留审计。正例必须核对目标池、扣减数量、新增流水及订单状态，不能只看请求成功。"
  },
  {
    "finding_id": "ACCEPTANCE-003",
    "severity": "minor",
    "sourceSection": "§1.1.3 单据追溯目标；§5.3 主链路；§6.1 核心对象；§8.3 单据可追溯",
    "evidence": "§8.3 要求“每跳都有 `ref_type + ref_id`”，但 §6.1 仅在 `StockMovement` 明列该字段对。逐跳取证方式和预期关联对象信息不足；查到一组记录不等于查到同一条单据链。",
    "question": "哪几跳必须用 `ref_type + ref_id`，哪些允许用外键？每一跳的预期记录是什么？",
    "acceptance": "从指定订单行出发，逐跳保留查询条件、引用键和预期记录标识；核对批次、到货单、库存流水与应收草稿。加入同 ISBN 的其他订单作为对照，断言其记录不会被纳入；断链或错链时用例必须失败。"
  },
  {
    "finding_id": "ACCEPTANCE-004",
    "severity": "major",
    "sourceSection": "§1.1.4 MARC 目标；§3.1.2 `MarcRecord`；§4.5 书目源依赖；§7 MARC 失败；§8.4 MARC 可下发；§9 D3",
    "evidence": "§8.4 的正例只检查 `READY`，不能证明完整记录实际导出，也不能证明输出来自主数据而非零售字段。负例要求拒绝，但未写明输出证据；`sha256` 的核验对象也未定义。",
    "question": "正例以哪个导出产物和来源记录为准？`sha256` 对哪份内容计算？D3 未确认时，样例验收能证明到哪一步？",
    "acceptance": "预先标注 20 条样例各自的预期结果。完整记录实际导出，指定字段与主数据一致，并保留来源、版本、导出产物及按约定对象复算的 `sha256`；缺字段记录留下缺项清单且不出现在产物中，即使零售侧有对应字段也不补齐。D3 未确认时，不以样例结果证明试点书目源可用。"
  },
  {
    "finding_id": "ACCEPTANCE-005",
    "severity": "major",
    "sourceSection": "§3.1.8 只读查询；§6.2 权限矩阵；§8.6 权限隔离",
    "evidence": "§8.6 已有跨组织 `403` 和审计要求，但只点名订单与库存，未明确覆盖按批次或 ISBN 查询、无显式授权的管理员，以及同组织但只有读权限的角色。状态码也不能证明响应未带出他组织数据。",
    "question": "哪些查询入口、角色和授权状态纳入负例？如何断言响应和审计均不带出未授权的业务数据？",
    "acceptance": "对跨组织直接查询和写入断言 `403`、有对应审计、无他组织业务数据或写入副作用；对列表及按批次、ISBN 查询，断言结果和汇总均不含他组织数据。另覆盖无显式授权的管理员及同组织只读角色越权写入，并用有权角色的正例排除入口整体不可用。"
  },
  {
    "finding_id": "ACCEPTANCE-006",
    "severity": "major",
    "sourceSection": "§5.1 到货／出库状态；§7 重复到货；§8.7 幂等",
    "evidence": "§8.7 只统计流水条数，不能证明余额只变一次、批次不重复创建、状态只推进一次，或到货重放返回原结果。未列并发重放、同键不同内容和中途失败后重试的判据。",
    "question": "如何区分正常重放与同键冲突？部分写入后重试，哪些对象必须恢复一致？",
    "acceptance": "对到货与出库分别验证重复提交、并发重放、同键不同内容和中断后重试。保留请求与响应、相关单据标识、前后池余额、流水和状态；相同操作只产生一次业务效果，到货重放返回原结果，同键异内容不会被当作成功重放。"
  },
  {
    "finding_id": "ACCEPTANCE-007",
    "severity": "minor",
    "sourceSection": "§5.1 订单状态；§5.3 分配失败；§7 批次余额不足；§8.2 批次强约束",
    "evidence": "§7 已定义余额不足时的错误码和状态不变，但 §8 未把它列为用例，也未覆盖缺批次分配、不静默换批次或未完成分配就请求出库。",
    "question": "如何证明分配失败后既没推进状态，也没在其他批次留下占用？",
    "acceptance": "分别验证余额不足、批次缺失和未分配即出库。前两种断言订单仍为 `received`、无新分配或占用、未切换批次；余额不足时核对提示的缺口数量。未分配即出库须拒绝，且无出库流水或余额变化。"
  },
  {
    "finding_id": "ACCEPTANCE-008",
    "severity": "minor",
    "sourceSection": "§5.3 应收草稿；§7 应收差异；§8.5 应收可对平",
    "evidence": "§8.5 给出了公式和差异处理，但未指定有独立预期金额的样例。§7 只列 `variance_ref` 作为证据；引用非空不能证明它指向正确差异单，也不能证明原单金额未变。",
    "question": "用什么输入和读回结果，分别证明应收算对、差异单关联正确、原单未被覆盖？",
    "acceptance": "至少用一笔多行订单，以已知数量和价格快照独立计算预期总额；另准备一笔预期不一致的样例，读回原单金额前后值、草稿金额及 `variance_ref` 指向的差异单，逐项比对。"
  },
  {
    "finding_id": "ACCEPTANCE-009",
    "severity": "major",
    "sourceSection": "§3.2 迁移范围；§7 迁移失败及回滚原则；§8.8 迁移安全",
    "evidence": "§8.8 只检查正常回填和关闭双写后可读，未覆盖实际失败后的回滚。§7 一处要求回滚 migration，另一处限制只回滚代码或配置；“对账差异 0”也未说明按什么维度计算。回滚对象和预期数据状态信息不足。",
    "question": "staging 中回填中断或双写单边失败后，哪些对象回滚、哪些保留？旧路径应读到什么值，按什么维度对账？",
    "acceptance": "在 staging 分别验证回填中断和双写单边失败，保留故障及回滚动作输出、旧读路径的预期与实际结果、按约定粒度生成的对账明细。差异不能靠总额抵消；未达到约定恢复状态时判失败，并保留审计与差异单。"
  }
]
```

# 你的任务
逐条只判三件事：
1. 有无原文依据：`evidence` 是否能指回 `sourceSection` 的 PRD 原文；不能只靠模型推断。
2. 是否与事实源矛盾：是否与 PRD 条款、D1–D4 待确认状态或“内部试点、非客户现场”边界冲突。
3. 是否可执行/可验收：`acceptance` 是否可观察、可机器判，是否依赖未确认项或本期不做项。

# 判定口径
- `accept`：原文依据成立，且 acceptance 可执行；不要求作者已改 PRD，只表示“这条问题成立、建议验收可用”。
- `reject`：没有原文依据，或与 PRD 原文/事实边界直接矛盾，或重复到无法独立执行。
- `needs-owner`：需要 Owner 做产品/商务/合规选择；依赖 D1–D4 未确认项；或 acceptance 需要本期不做的能力才能执行。
- 不确定就 `needs-owner`，不要编依据。
- 不得因为“模型说通过”就给 accept；不得把模型原文当事实。

# 输出格式
只输出 JSONL，每行一个对象，不要 Markdown 表格、不要解释段、不要前言。
必须覆盖全部 26 个 `finding_id`，每个恰好一次。字段固定为：
{"finding_id":"DEMAND-001","verdict":"accept|reject|needs-owner","reason":"不超过80字","evidence_anchor":"PRD 小节或原文短句","fact_conflict":"none 或具体冲突小节","executable":"pass|partial|fail"}

# 额外约束
- `reason` 必须说明是三类判断中的哪一类，不复述模型原文。
- `evidence_anchor` 必须能对上 PRD 的 `§` 小节或 D1–D4；对不上就 reject 或 needs-owner。
- `executable` 只评 acceptance，不评代码实现难度。
- 不要输出 `PASS`、`REJECT` 作为整体结论；只输出逐条 verdict。
