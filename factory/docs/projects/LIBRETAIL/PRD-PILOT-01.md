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


## 10. Review Log

### 10.1 交叉复核结论（2026-11-27）

- `review_id`：`STEP08-MERGE-20261127`
- 被审 PRD 原文哈希：`D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452`（Step 07 审稿至 Step 08 复核期间未改动正文；本节为追加日志）
- Step 07 候选：26 条，来源 `openai-codex/gpt-6.2-sol` 三遍 `/side`，见 `PRD-REVIEW-20261127.json`
- 验收位复核：26 条，`deepseek-account/deepseek-flash`，见 `STEP08-REVIEW-VERIFY.md`
- 架构位复核：26 条，`minimax-api/MiniMax-M3.1-Flash`，见 `STEP08-REVIEW-ARCH.md`
- 合并规则：两方同判沿用；任一方不同判进 `needs-owner`；`reject` 只用于重复项，保留主证据
- 复核前：accept 14 / reject 2 / needs-owner 10；22 条同判，4 条分歧
- Owner 裁决后：accept 23 / reject 3
- Owner 决策：7 个 `decisionKey`，覆盖 10 条 `needs-owner`，见 `STEP08-OWNER-DECISIONS.json`

模型复核只作为意见，不作为验收证据。`accept` 条目均保留 PRD 原文锚点和建议验收；没有“模型说通过所以通过”。

### 10.2 逐条结论

| finding_id | 严重度 | 复核前 | 最终 | decisionKey | 依据摘要 |
|---|---|---|---|---|---|
| ACCEPTANCE-001 | major | needs-owner | accept | D-RETAIL-OUTBOUND-SCOPE | 验收：依据成立：§8.1 只验零售动馆配、漏馆配动零售；零售出库入口未定，夹具是否计链路须由 Owner 决定。；架构：可执行类：§8.1 两项断言在零售未扣减时也会通过，双向扣减加前后余额可机器判 |
| ACCEPTANCE-002 | major | accept | accept | — | 可执行类：§8.2 以通用 4xx 判拒、未断言无副作用，逐项业务错误加前后余额可机器判 |
| ACCEPTANCE-003 | minor | reject | reject | — | 重复类：逐跳引用对取证与对照已含在 DEMAND-007 的验收内，无独立增量 |
| ACCEPTANCE-004 | major | accept | accept | — | 可执行类：§8.4 只查 READY、§6.1 的 sha256 未定义核验对象，导出产物与复算可判，不依赖 D3 |
| ACCEPTANCE-005 | major | accept | accept | — | 可执行类：§8.6 只点名订单与库存，未覆盖按批次/ISBN 查询与无授权管理员，403 加无数据可判 |
| ACCEPTANCE-006 | major | accept | accept | — | 可执行类：§8.7 只数流水条数，余额只变一次、状态只推进一次、批次不重复创建均可读回断言 |
| ACCEPTANCE-007 | minor | accept | accept | — | 可执行类：§7 已定余额不足行为但 §8 未列用例，三类拒绝后状态与占用可机器判 |
| ACCEPTANCE-008 | minor | accept | accept | — | 可执行类：§8.5 只有公式、§7 仅列 variance_ref，独立算总额与读回前后值可机器判 |
| ACCEPTANCE-009 | major | reject | reject | — | 重复类：回填中断、双写单边失败、旧路径预期与对账粒度已含在 BOUNDARY-008 验收内 |
| BOUNDARY-001 | major | needs-owner | accept | D-BATCH-SPLIT-SCOPE | 依据成立：状态机无分批推进条件，订单行只有单个 batch_id；是否支持分批到货属范围选择，须由 Owner 决定。 |
| BOUNDARY-002 | major | needs-owner | accept | D-CANCEL-RETURN-SCOPE | 依据成立：取消后状态与释放失败后重试未定义；取消/退货是否本期属产品选择，须由 Owner 决定后才能判。 |
| BOUNDARY-003 | major | accept | accept | — | 可执行类：§6.1 池键四维、§8.2 只覆盖缺批次与订单类型错，维度不匹配四类负例可机器判 |
| BOUNDARY-004 | major | needs-owner | reject | D-B4-CONCURRENCY-FINDING（并入 DEMAND-003） | 验收：与 DEMAND-003 同一预占结转问题，判据重复无新增；并发抢批在 PRD 无原文，不能独立执行。；架构：可执行类：§7 余额不足须拒绝，§5.2 预占口径未定；并发抢批为独立场景，可单独立用例 |
| BOUNDARY-005 | major | accept | accept | — | 可执行类：§6.1 LibraryBatch/StockMovement 未列 org_id、§6.2 按 org_id+role 判定，归属判定用例可机器判 |
| BOUNDARY-006 | major | accept | accept | — | 可执行类：§7 只写去重返回原结果、§8.7 只数条数，幂等作用域与中断恢复可判定 |
| BOUNDARY-007 | minor | needs-owner | accept | D-VARIANCE-CLOSE-SETTLE | 验收：依据成立：§5.1 closed=已生成应收草稿，§7 差异只写差异单；差异下状态与草稿可读回比对。；架构：依赖 Owner 放行口径：带差异草稿能否关单结算属金额放行规则，PRD 未定 |
| BOUNDARY-008 | major | accept | accept | — | 可执行类：§7 迁移失败行与同节回滚原则自相矛盾，且与 §4.7 无 migrations 事实冲突，须落命令 |
| BOUNDARY-009 | minor | needs-owner | accept | D-D2-PURCHASE-FIELDS | 依据成立：主链路依赖采购单两字段，D2 未确认；停在哪一步属 D2 待定项，须由 Owner 决定。 |
| BOUNDARY-010 | minor | accept | accept | — | 可执行类：§4.5 限定无源只做骨架、§7 只覆盖字段不全，三种情形可分别验收，不依赖 D3 答案 |
| DEMAND-001 | major | needs-owner | accept | D-RETAIL-OUTBOUND-SCOPE | 验收：依据成立，但PRD自身冲突：§3.2 不做零售订单，§8.1 又要求验收零售出库；验收入口须由 Owner 决定。；架构：可执行类：§3.2 与 §8.1 口径冲突确有原文，夹具写流水的验收入口不依赖本期不做项 |
| DEMAND-002 | major | needs-owner | accept | D-D2-PURCHASE-FIELDS | 依据成立：§5.3 要求采购单带两字段，D2 却称待定；字段与批次占位关联须由 Owner 决定后才能验。 |
| DEMAND-003 | major | accept | accept | — | 可执行类：§5.2 预占与出库都写负数流水、§8.2 定余额=入-出，结转口径未定义，验收可机器判 |
| DEMAND-004 | major | needs-owner | accept | D-D3-MARC-RELEASE | 依据成立：§8.4 列可下发，但 D3 书目源未确认；发布门槛须由 Owner 决定，样例级验收可先跑。 |
| DEMAND-005 | minor | needs-owner | accept | D-CANCEL-RETURN-SCOPE | 依据成立：§5.2 退货标可选，§6.2 权限矩阵无取消/退货行；哪些动作入本期属产品范围，须由 Owner 决定。 |
| DEMAND-006 | minor | accept | accept | — | 可执行类：§3.1 折扣口径占位、§6.1 仅有 price_snapshot，快照形成时点与缺失阻断可机器判 |
| DEMAND-007 | minor | accept | accept | — | 可执行类：§8.3 要求每跳有引用对，§6.1 仅在 StockMovement 明列，逐跳列键可查可判 |

### 10.3 Owner 裁决

- **D-RETAIL-OUTBOUND-SCOPE = A**：本期不新增零售出库入口。§8.1 的零售侧只允许用测试夹具写入扣减流水，验收结论限定为“两池数据隔离”，不得表述为零售出库链路已验证。（覆盖 DEMAND-001, ACCEPTANCE-001）
- **D-D2-PURCHASE-FIELDS = A**：本期新增采购单 order_type 与 batch_no 字段并走 migration；字段未就绪时，采购需求到收货链路在对应步骤明确阻断，不得按 ISBN 猜测目标批次或库存池。（覆盖 DEMAND-002, BOUNDARY-009）
- **D-D3-MARC-RELEASE = A**：本期只交付书目适配器骨架和样例级验收；D3 未确认前不承诺试点 MARC 可下发，不把样例当成真实来源验证。（覆盖 DEMAND-004）
- **D-CANCEL-RETURN-SCOPE = A**：本期支持取消未出库订单并释放占用；退货不入本期，出库后退货请求明确拒绝且不改库存。（覆盖 DEMAND-005, BOUNDARY-002）
- **D-BATCH-SPLIT-SCOPE = A**：本期不支持一单多批次或分批到货；一行一批次，到货不足停在 received 并提示缺口；批次拆分留到下期。（覆盖 BOUNDARY-001）
- **2026-11-27 08:45 Owner 改判：D-BATCH-SPLIT-SCOPE = B**。图书馆配支持分批到货：一张采购单可对应多条 `LibraryBatch`；每张入库单确认后创建一条批次，`purchase_order.batch_no` 只保留首批基准号。以 `DEC-052` 为准，本行 A 记录保留为原始审稿历史。
- **D-VARIANCE-CLOSE-SETTLE = A**：有应收差异时不自动关单；保留差异单，须结算员人工放行后才能结算；本期不做自动调整单。（覆盖 BOUNDARY-007）
- **D-B4-CONCURRENCY-FINDING = A**：BOUNDARY-004 不单列为独立 finding；其并发断言并入 DEMAND-003 的验收用例：两个订单各抢 6 册不超分配，失败请求不留下部分占用。（覆盖 BOUNDARY-004）

### 10.4 证据索引

- 合并表：`STEP08-MERGE.md` / `STEP08-MERGE.json`
- 复核原文：`STEP08-REVIEW-VERIFY.md` / `STEP08-REVIEW-ARCH.md`
- Owner 裁决：`STEP08-OWNER-DECISIONS.md` / `STEP08-OWNER-DECISIONS.json`
- 最终结论：`STEP08-RESOLVED.json`
- 决策记录：`DECISION_LOG.md` `DEC-047`
