你是只读审稿员，不是作者，也不是签字人。
下面是同一份已脱敏 PRD 审稿包。请只审“验收标准”：
1. 每条验收是否可观察、可机器判，是否有明确通过/失败条件；
2. 验收是否覆盖目标里的每个成功标准；
3. 是否存在“页面存在/接口返回 200”就当成通过的弱验收；
4. 是否有数据泄露、跨组织、幂等、回滚的负向用例；
5. 验收需要的证据是否写清（SQL、日志、文件、sha256、对账结果）。

只输出有原文依据的候选发现；不要写完整 PRD，不要改文件，不要假设包外事实。
每条必须带：finding_id、severity、sourceSection、evidence、question、acceptance。
没有原文依据的，不要输出；无法判断写“信息不足”，不要编。
本轮只审：验收标准。

# PRD 审稿包

## 0. 元信息

- review_id: PRD-LIBRETAIL-PILOT-01-ACCEPTANCE
- project_id: LIBRETAIL
- source_hash: b99e219035ca98c8da0f17b9f8cbc75ae495fb8cf4989b82a06fc75130ce2f01
- pass: acceptance
- purpose: 只做候选发现，不写 PRD，不改文件，不签 PASS/REJECT
- 事实边界：以下为已脱敏 PRD；未确认项明确标“待确认”，不要补默认值
- 脱敏声明：客户/组织使用占位编码；不含真实联系人、手机号、地址、合同价、密钥、生产数据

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
