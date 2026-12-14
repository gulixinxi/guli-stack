# 图书馆配 + 零售系统 — 建设蓝图 v0.1

plan-format: 1

## Objective

在现有 `D:\guli\projects\book-wholesale` 的基础上扩展出「图书馆配 + 零售」两条业务线：一份图书主数据、两个库存池、两类订单、两套结算口径。先馆配、后零售，每一步都能机器核验，不另起一套系统。

## 现状事实（规划前已核对）

- `book-server`：NestJS 10 + Prisma 5 + MySQL；已有 `Book`、`Supplier`、`PurchasePlan`、`PurchaseOrder`、`PurchaseReceipt` 等模型和模块。
- `book-admin`、`portal-web`：Vue 3 + Element Plus，已有管理端与门户端骨架。
- `Book.stockQty` 是**单个整数库存**，没有批次、库存池、库存流水；`PurchaseReceiptItem` 只有 `receivedQty`。
- 没有 `Organization`、`LibraryBatch`、`SalesOrder`、`PriceRule`、`MarcRecord`、`Settlement` 这些对象。
- 该目录当前不是 Git 仓库；没有测试配置、没有 Prisma migrations。
- 现有采购链路是“采购计划 → 采购单 → 到货单 → 增加 `Book.stockQty`”，不能直接承载馆配批次池和零售池。

## Constraints

- 子 Agent 开始前先读本文件与 `D:\guli\projects\book-wholesale` 的 `README`、`book-server/prisma/schema.prisma`。
- 技术栈沿用现有：NestJS 10、Prisma 5、MySQL 8、Vue 3、Element Plus；不引入微服务、不换框架。
- v1 是**单运营主体、多组织**：一个部署服务多个图书馆客户和零售门店，用 `org_id` 区分；不做 SaaS 多租户计费。
- `Book.stockQty` 在迁移期只作兼容快照，不再是库存真相；库存真相必须是 `StockMovement + InventoryPool`。
- 写审分离：MiniMax 负责实现/设计稿，DeepSeek 负责独立复审；网页版 GPT 只做人工第二意见，不进自动流水线。
- 本计划是 direct workflow：没有远程仓库和 CI 时，按步骤直接改文件；每个 Step 结束必须留证据。

## Prerequisites

- [ ] Owner 确认路线：`共用一份图书主数据 + 双库存池，馆配先、零售后`。
- [ ] Owner 对 D1–D4 给出方向：两池能否互调、采购单是否已有订单类型/批次号、ISBN/MARC 来源、馆配与零售是否同一开票主体。
- [ ] 确认一个馆配试点客户、一个零售试点门店；没有试点就不进入 Step 07。
- [ ] 对现有 MySQL 做一次全量备份，并在 staging 库恢复验证。
- [ ] 若 `book-wholesale` 仍不是 Git 仓库，先 `git init`、补 `.gitignore`、做 baseline commit；禁止把 `.env` 和密钥入库。
- [ ] 确认 MARC 数据源：谁提供、更新频率、字段完整度；没有来源时 Step 06 只能做适配器骨架，不能宣称“MARC 可下发”。

## Design Decisions

1. **扩展现有 book-wholesale，不新建 libretail 仓库。** 现有目录已有图书、供应商、采购单、到货单和管理端骨架；另起一套会把供应商与采购能力重复一遍。
2. **模块化单体。** 在 `book-server/src` 内按领域分模块：`catalog`、`inventory`、`library`、`retail`、`pricing`、`settlement`、`audit`；不拆服务。
3. **库存用流水账，不用单字段。** 新增 `InventoryPool`（池）和 `StockMovement`（只追加流水）；`Book.stockQty` 只保留为兼容快照，最终由池余额派生。
4. **一份书目主数据，两个池。** `Book` 继续做书目主数据；`InventoryPool` 用 `(book_id, org_id, pool_type, batch_id)` 唯一键。`pool_type` 至少 `LIB_BATCH`、`RETAIL`、`LEGACY`。
5. **销售订单与采购订单分开。** 现有 `PurchaseOrder` 是向供应商采购；新增 `SalesOrder` 表示图书馆客户订单/零售订单，用 `channel = LIBRARY | RETAIL` 区分，禁止复用采购单表。
6. **馆配批次是出库前置条件。** 任何 `LIB_BATCH` 出库必须带 `batch_id + order_type`；零售出库只允许扣 `RETAIL` 池。
7. **价格是规则，不是订单上的一个字段。** 新增 `PriceRule`（按组织、渠道、书目、会员等级、生效时间）；订单行保存价格快照和规则来源。
8. **MARC 从主数据生成，不从零售侧另建。** 新增 `MarcRecord` 保存原始 MARC、解析结果、来源、版本、sha256；导出走独立接口。
9. **迁移期双写，不直接删旧字段。** 新库存表上线后，到货/出库同时写 `StockMovement` 和旧 `stockQty`；对账通过后切读新表，再评估删旧字段。
10. **多项目 DSH 用“项目=群”做边界。** 公共岗位是模板；跨项目时每个项目一个群、每个群独立 session 和 group memory；Bot 级 memory 只放通用方法，不写项目价格/库存/客户事实。
11. **GPT 只做受控审稿。** 优先用 `dsh-chatgpt-plan` 的官方 Sign in with ChatGPT 通道（消耗 ChatGPT 方案额度，不消耗 API Key 额度）；不抓网页接口、不做自动 worker、不粘贴客户数据或密钥。网页版只做人工第二意见；自动流水线仍用 MiniMax/DeepSeek 或官方 API。

## Invariants

每个 Step 完成后必须保持：

- 任何库存池余额不得为负；`SUM(StockMovement.qty_delta) = InventoryPool.balance_qty`。
- 同一 ISBN 可以同时存在 `LIB_BATCH` 和 `RETAIL` 两个池，但任何一次扣减只能命中一个池。
- `LIB_BATCH` 出库必须同时有 `batch_id` 和 `order_type=LIBRARY`；缺一即拒绝。
- `RETAIL` 订单不得扣 `LIB_BATCH`；退换货必须回到原订单和原池。
- 馆配订单的 MARC 只能来自 `MarcRecord`，不得由零售侧临时拼字段。
- 订单行价格必须有 `price_rule_id` 或明确的“手工价”标记；不得出现无来源金额。
- 订单、批次、库存流水、结算单必须能通过 `ref_type + ref_id` 追到同一单据链。
- 结算应收/应付/实收必须能按订单和组织对平；差异必须落差异单，不得静默改数。
- 每次库存、价格、订单状态变更都写审计事件，带 actor、时间、幂等键、来源。

## Agent Autonomy Boundary

**Autonomous**：本地文件编辑、构建、单元/契约测试、只读审计、生成迁移草稿、更新文档。

**User-confirmed**：在现有数据库执行 migration、回填/删除数据、切换读写开关、部署、对外发布、修改生产配置、删除任何现有表或字段。

## Prescription Calibration

- **Zero freedom**：数据库迁移顺序、`StockMovement` 字段、`pool_type` 枚举、`order_type` 枚举、验收 SQL、密钥与 `.env` 处理。
- **Low freedom**：模块拆分、API 路由命名、测试组织、迁移脚本结构；按意图实现，可调整细节。
- **High freedom**：具体业务代码、DTO 字段顺序、前端布局、注释与 commit message。

## Steps

### Step 01: G0 事实冻结、Git 基线与 Owner 决策 [ ]

**Size**: S
**Agent**: default

**Context**：当前没有可回滚的 Git 基线，路线决策也仍是“待 Owner 确认”。本步只做事实与决策，不改业务代码。

**Tasks**：
1. 若 `book-wholesale` 不是 Git 仓库：`git init`，补 `.gitignore`（至少排除 `.env`、`node_modules`、`dist`、`*.log`、数据库备份），做 baseline commit。
2. 记录现有表行数、`Book.stockQty` 汇总、采购单/到货单样本各 1 条到 `docs/projects/LIBRETAIL/BASELINE.md`。
3. 把 `决策单-路线-01.md` 的 D1–D4 变成 Owner 可勾选清单；未确认项标 `OPEN`。
4. 写 `SCOPE.md`：v1 做/不做；明确不做独立商城前台、支付网关、物流对接、完整财务总账、SaaS 多租户。
5. 确认试点客户/门店；没有试点则记录 `PILOT=UNSET`，后续 Step 07 不得启动。

**Rollback**：文档可删；Git init 不回滚，但 baseline commit 必须保留。

**Verification**：
- [ ] `git status` 干净，`.env` 未被跟踪。
- [ ] `BASELINE.md` 有表行数、库存汇总、样本。
- [ ] `决策单-路线-01.md` 的 D1–D4 每项都有 `OPEN` 或 `CONFIRMED`。

**Exit criteria**：Owner 在决策单上确认路线；D1–D4 至少全部有方向；Git baseline 存在。

---

### Step 02: DSH 多项目操作层（与 Step 03 可并行） [ ]

**Size**: M
**Agent**: default

**Context**：当前 P0 只读原型只覆盖单项目，而且只收 `questions`。0.5.8 的隐藏群 Session 会把审批卡吞在成员会话里；多项目并行必须同时解决“问题 + 审批 + 记忆 + 阶段证据”。

**Tasks**：
1. 在 `docs/agents/` 写 `PROJECT-ISOLATION.md`：项目=群；公共岗位=模板；Bot 级 memory 只放通用方法；项目事实只进 group memory 或项目 memory。
2. 给 `Question / Decision / Approval / Task / MemoryRecord` 设计 `projectId` 字段；P0 原型增加项目筛选、按项目分组和审批类型。
3. 定 WIP：一个 Bot 同一时间只接一个 active task；其余排队；跨项目不共用直接单聊。
4. 定决策入口：Owner 在任意 Bot 单聊回答后，系统广播到项目群和相关 Bot；重复问题标 `superseded`，冲突不静默覆盖。
5. 在 `bots.json` 增加 `project_scope` 字段（`*` 表示模板，具体值表示项目实例），先不复制 Bot。
6. 项目群启用 `group goal` 模式：每个阶段写 `acceptance`，`pass` 必须提交 `evidence`（文件路径、测试输出、对账结果）；没有证据不允许过关。

**Rollback**：只改文档和原型，删文件即可。

**Verification**：
- [ ] 打开 P0 原型，切换项目后“待我处理”列表随之过滤。
- [ ] 两条同主题问题只在同一 `projectId + decisionKey` 内合并。
- [ ] 审批卡也能进入待确认中心，且能回到原 Bot/群回答。
- [ ] `PROJECT-ISOLATION.md` 明确“公共岗位不直接持有项目事实”。
- [ ] 没有 evidence 的 group goal 阶段不能 `pass`。

**Exit criteria**：多项目数据模型、审批入口与阶段证据规则写死，后续产品开发按此执行。

---

### Step 03: 测试/迁移基线 [ ]

**Size**: M
**Agent**: default

**Context**：现有后端没有测试配置和 migrations，直接改库存模型风险不可控。先补最小安全网，不写业务功能。

**Tasks**：
1. 在 `book-server` 增加最小测试配置（Nest 默认 Jest + Supertest；若现有构建不兼容，改用仓库已能运行的测试框架）。
2. 增加 `npm test` 脚本；先覆盖健康检查、登录、图书列表、采购单列表、到货单列表 5 条 smoke。
3. 用 `npx prisma migrate diff` 从现有数据库生成 baseline migration 草稿；不执行 reset，不删除数据。
4. 增加 `scripts/verify_invariants.sql`：库存非负、订单金额=行合计、到货数量≤订单数量、软删除不参与统计。
5. 全量备份 staging 数据库；记录恢复命令。

**Rollback**：测试文件可删；migration 草稿可删；数据库只读备份，不动生产。

**Verification**：
- [ ] `npm run build` 通过。
- [ ] `npm test` 通过，5 条 smoke 全绿。
- [ ] `npx prisma validate` 通过。
- [ ] staging 恢复演练成功，记录耗时。

**Exit criteria**：有可运行的测试入口、baseline migration 草稿、可恢复的数据库备份。

---

### Step 04: 目标领域模型与 ADR [ ]

**Size**: M
**Agent**: strongest

**Context**：本步只定模型和边界，不写业务代码。后续迁移以这里的表为准。

**Tasks**：
1. 在 `book-server/prisma/schema.prisma` 增加模型草稿：
   - `Organization`（`type=LIBRARY|RETAIL|OPERATOR`）
   - `InventoryPool`（`bookId, orgId, poolType, batchId?, balanceQty`）
   - `StockMovement`（`poolId, qtyDelta, orderType, refType, refId, idempotencyKey, actor, occurredAt`）
   - `InventoryBatch`（`batchNo, bookId, orgId, supplierReceiptId?, libraryOrderId?`）
   - `SalesOrder / SalesOrderItem`（`channel=LIBRARY|RETAIL`）
   - `PriceRule`（`orgId, channel, bookId, memberLevel?, effectiveFrom/To`）
   - `MarcRecord`（`bookId, rawMarc, parsedJson, source, version, sha256`）
   - `SettlementDoc / SettlementLine`
2. 写 `docs/projects/LIBRETAIL/ADR-01.md`：为什么单主数据双池、为什么销售单独立、为什么流水账、为什么 v1 不做多租户。
3. 标出与现有模型的兼容映射：`Book → Book`，`PurchaseReceipt → 入池来源`，`Book.stockQty → LEGACY 池/兼容快照`。
4. 请架构位和验收位各做一次只读评审，结论落 ADR 的 Review Log。

**Rollback**：schema 草稿可删；不改数据库。

**Verification**：
- [ ] `npx prisma validate` 通过。
- [ ] ADR 包含四条硬规则和五个验收口径。
- [ ] 每个新表都有唯一键、索引、软删除/审计策略。

**Exit criteria**：模型评审通过；没有“待定字段”进入迁移。

---

### Step 05: 组织与库存底座迁移 [ ]

**Size**: L
**Agent**: strongest

**Context**：这是最危险的一步。现有 `Book.stockQty` 只能迁到一个 `LEGACY` 池；不能猜它是馆配还是零售。迁移期双写，切读前必须对账。

**Tasks**：
1. 生成 migration：新增 `Organization`、`InventoryPool`、`StockMovement`、`InventoryBatch`；不删 `Book.stockQty`。
2. 为现有运营主体建 `Organization(type=OPERATOR)`；为已知图书馆/门店建 `LIBRARY/RETAIL` 组织；未知先不建。
3. 回填：每个 `Book.stockQty > 0` 建一个 `poolType=LEGACY` 的池，余额=当前库存；写一条 `OPENING` 流水，`refType=LEGACY_BACKFILL`。
4. 修改到货入池逻辑：写新流水 + 同步旧 `stockQty`；用 feature flag `INVENTORY_LEDGER_WRITE` 控制。
5. 写对账脚本：`Book.stockQty` 总和 = `LEGACY/RETAIL` 池余额总和；差异必须为 0 才允许切读。
6. 在 staging 跑一次全量迁移 + 回填 + 对账；记录耗时与差异。

**Rollback**：保留数据库备份；关闭 feature flag；删除新表或回滚 migration。不得直接改旧 `stockQty` 数据。

**Verification**：
- [ ] staging 迁移后 `verify_invariants.sql` 全绿。
- [ ] 回填条数 = 有库存的 Book 数；余额差异=0。
- [ ] 到货单样本双写后，新流水与旧库存增量一致。
- [ ] 关闭 flag 后旧链路仍正常。

**Exit criteria**：staging 双写稳定；对账 0 差异；Owner 允许进入 Step 06。

---

### Step 06: 图书主数据与 MARC 管线 [ ]

**Size**: M
**Agent**: default

**Context**：现有 `Book` 没有 MARC 字段。MARC 必须是可追溯的导入/生成结果，不能在导出时临时拼。

**Tasks**：
1. 建 `MarcRecord` 与导入 staging 表；支持 MARC ISO2709 / MARCXML 两种输入（按实际来源二选一，不假装都支持）。
2. 做字段校验：ISBN、题名、责任者、出版者、出版日期、分类、价格；缺失字段进 `ISSUES` 列表，不静默丢。
3. 做 `Book` 匹配：优先 ISBN 规范化匹配；无 ISBN 时进人工匹配队列，不自动合并。
4. 做导出接口：按 `bookId` 或批次导出 MARC；导出文件带 sha256 和字段完整度报告。
5. 用 20 条真实/样例书目跑通导入→匹配→导出；失败样本必须可重试。

**Rollback**：删除 `MarcRecord`/staging 表；不碰 `Book` 原字段。

**Verification**：
- [ ] 20 条样本导入成功/失败原因可查。
- [ ] 导出 MARC 可被至少一个 MARC 阅读器解析。
- [ ] 缺字段样本不被标记为“可下发”。

**Exit criteria**：有可复现的 MARC 导入/导出样本和问题清单；MARC 来源已确认。

---

### Step 07: 馆配采购、批次与到货入池 [ ]

**Size**: L
**Agent**: strongest

**Context**：馆配不是零售的复本；同一个 ISBN 到货后必须进入 `LIB_BATCH` 池，批次号是后续出库和结算的锚点。

**Split gate**：若本步改动超过 15 个文件，或“客户订单”和“到货入池”无法在一个评审会话内看完，拆成 07a（客户订单/采购关联）和 07b（到货入池/追溯）；更新依赖图。

**Tasks**：
1. 新增 `SalesOrder(channel=LIBRARY)` 的创建/编辑/确认；客户是 `Organization(type=LIBRARY)`。
2. 复用现有 `PurchasePlan/PurchaseOrder/PurchaseReceipt` 做供应商采购；在到货行补 `batchNo`、`orderType=LIBRARY`。
3. 到货确认时创建 `InventoryBatch`，并按批次写入 `InventoryPool(LIB_BATCH)` 与 `StockMovement(IN)`。
4. 建立批次状态：`created → received → processing → ready → shipped → settled`；状态迁移必须写审计。
5. 加“批次–订单–到货单”追溯查询；没有批次号的入库直接拒绝。

**Rollback**：关闭馆配 feature flag；保留旧采购/到货链路；新表可回滚。

**Verification**：
- [ ] 一条馆配订单关联一个供应商采购单和到货单。
- [ ] 到货 2 本后 `LIB_BATCH` 余额=2，`RETAIL` 余额不变。
- [ ] 缺 `batchNo` 的到货被拒绝，错误信息给出下一步。
- [ ] 追溯查询能返回订单→采购单→到货单→批次→流水。

**Exit criteria**：馆配批次入池闭环；库存不串；证据链完整。

---

### Step 08: 馆配履约与应收 [ ]

**Size**: L
**Agent**: strongest

**Context**：馆配出库必须从指定批次扣减；加工、配送、结算都要能回到同一订单链。

**Split gate**：若“批次分配/出库”和“加工/配送/应收草稿”超过 15 个文件，拆成 08a（分配/出库）和 08b（履约/应收草稿）。

**Tasks**：
1. 实现批次分配：按订单行指定 `batchId`；不允许跨批次混扣同一条行。
2. 实现加工/配送状态与出库：出库写 `StockMovement(OUT)`，带 `orderType=LIBRARY`、`batchId`、`refId`。
3. 实现馆配应收草稿：按订单行金额生成 `SettlementDoc(type=RECEIVABLE, status=DRAFT)`；只做金额计算，不实现总账。
4. 实现取消/退货：必须回到原批次、原订单；不能直接加回总库存。
5. 加验收查询：订单数量=出库+未发；批次余额=入库-出库；应收草稿=订单行合计。

**Rollback**：关闭馆配履约 flag；已出库数据只做冲正流水，不物理删除。

**Verification**：
- [ ] 一张馆配订单全流程可走通：下单→采购→到货→批次→加工→出库→应收。
- [ ] 出库后批次余额减少，零售池不变。
- [ ] 任意出库缺 `batchId` 或 `orderType` 被拒绝。
- [ ] 应收金额与订单行合计一致。

**Exit criteria**：馆配 MVP 闭环；验收位 PASS；无跨池扣减。

---

### Step 09: 零售价格、订单与退换（可与 Step 08 并行） [ ]

**Size**: L
**Agent**: default

**Context**：零售与馆配共用书目主数据，但价格、会员、促销、退换是独立规则；零售订单只能扣 `RETAIL` 池。

**Split gate**：若“价格规则/会员”和“订单/退换”超过 15 个文件，拆成 09a（价格/会员）和 09b（订单/退换）。

**Tasks**：
1. 建 `PriceRule`：零售价、会员价、促销价；生效时间、组织、书目、会员等级；禁止在订单里硬编码价格。
2. 建会员/门店基础对象（v1 可用现有 SysUser + Organization 扩展，不新造一套账号）。
3. 实现零售订单：下单→锁价→扣 `RETAIL` 池→收款→开票/小票；订单行保存价格快照。
4. 实现退换：回到原订单、原 `RETAIL` 池；退款金额不得超过原行金额。
5. 实现零售对账：订单实收=收款流水；退款=退款流水；库存=原池回补。

**Rollback**：关闭零售 feature flag；已收款订单只做冲正，不删单。

**Verification**：
- [ ] 同一 ISBN 的零售订单只动 `RETAIL` 池，`LIB_BATCH` 余额不变。
- [ ] 会员价/促销价按生效时间命中；订单行能追到 `price_rule_id`。
- [ ] 退换回原池；退款不超过原金额。
- [ ] 收款/退款/订单三方对平。

**Exit criteria**：零售 MVP 闭环；价格不串、库存不串。

---

### Step 10: 统一结算、分账与对账 [ ]

**Size**: M
**Agent**: strongest

**Context**：馆配应收、零售实收、供应商应付必须分账；不能把三类金额混在一个余额里。

**Tasks**：
1. 完成 `SettlementDoc / SettlementLine`：应收、应付、实收、退款四类；每行带 `orderId/orgId/refType`。
2. 建供应商应付：到货/发票/付款三类单据；与采购单、到货单关联。
3. 建对账单导出：按组织、订单、批次、日期；输出 CSV/XLSX，带 sha256。
4. 建差异单：金额差、数量差、库存差都生成 `VarianceDoc`，必须人工处理，不静默改数。
5. 写日结/月结检查 SQL：应收=订单合计；实收=收款流水；应付=到货/发票口径。

**Rollback**：结算表可回滚；已导出文件保留版本，不覆盖。

**Verification**：
- [ ] 三类金额在各自科目下对平。
- [ ] 差异单能定位到订单/批次/流水。
- [ ] 对账文件 sha256 与导出记录一致。

**Exit criteria**：分账可对；差异可追；财务字段口径经 Owner 确认。

---

### Step 11: 验收 Harness 与试点 [ ]

**Size**: M
**Agent**: default

**Context**：最终验收不能靠人眼看页面，必须把五个口径变成可执行检查。

**Tasks**：
1. 建 `tests/libretail/`：库存不串、价格不串、MARC 可下发、单据可追溯、分账可对，五项各至少 3 个断言。
2. 建 golden dataset：2 个图书馆、2 个门店、10 本书、3 个批次、5 个订单；可重复初始化。
3. 跑一遍端到端：馆配下单→采购→到货→批次→出库→应收；零售下单→会员价→退换→实收。
4. 让验收位只读判定 PASS/REJECT；PASS 必须附 `evidence`（测试输出、文件路径、对账结果、sha256）；REJECT 必须附证据位置和复现步骤。
5. 把 Step 01–12 的阶段验收映射到项目群 `group goal`；阶段 `pass` 没有 evidence 直接拒绝。阶段定义、任务权重和证据格式统一见 `../DSH-OPS/GOAL-GATE.md`，机器检查用 `scripts/check-goal-evidence.mjs`，不复制第二套标准。
6. 试点客户/门店小流量跑 1 周；记录差异和人工补救。

**Rollback**：测试数据独立 schema/库；不影响生产。

**Verification**：
- [ ] 五项验收全部自动化，失败能定位到表/单号。
- [ ] 端到端脚本可重复执行，结果稳定。
- [ ] 验收位 PASS 带 evidence，不是只有一句“通过”。
- [ ] 试点无阻断差异。

**Exit criteria**：五项口径全绿；试点可以进入切读。

---

### Step 12: 切读、迁移与运行手册 [ ]

**Size**: M
**Agent**: strongest

**Context**：最后一步才切库存真相，从 `Book.stockQty` 切到 `InventoryPool + StockMovement`。切读必须可回滚。

**Tasks**：
1. 切读前再跑一次全量对账；差异必须为 0 或已开差异单。
2. 打开 `INVENTORY_LEDGER_READ`，新读路径上线；旧 `stockQty` 只做兼容展示。
3. 写运行手册：日结、月结、差异处理、批次追溯、回滚开关、数据库恢复。
4. 写告警：负库存、批次缺号、订单金额不平、MARC 缺字段、结算差异。
5. 观察 7 天；无阻断差异后再评估删除旧字段/旧逻辑。

**Rollback**：关闭 `INVENTORY_LEDGER_READ` 回旧读路径；数据库保留切读前备份；不删旧字段。

**Verification**：
- [ ] 切读后所有订单/库存查询与对账一致。
- [ ] 回滚演练成功，旧读路径可用。
- [ ] 告警能触发并给出下一步。

**Exit criteria**：生产切读稳定 7 天；运行手册可交接；Owner 签收。

---

## State Snapshot

- Step 04 后：schema 有 `Organization / InventoryPool / StockMovement / InventoryBatch / SalesOrder / PriceRule / MarcRecord / SettlementDoc` 草稿，数据库未变。
- Step 05 后：数据库有上述库存底座；`Book.stockQty` 仍在，新增 `LEGACY` 池；旧链路双写。
- Step 08 后：馆配订单可走完整链路；`LIB_BATCH` 池有真实流水；应收可生成。
- Step 09 后：零售订单可走完整链路；`RETAIL` 池独立；价格规则可追溯。
- Step 12 后：读路径切到 `InventoryPool + StockMovement`；`Book.stockQty` 仅兼容。

## Dependency Graph

```text
01 G0
├── 02 DSH 多项目操作层（可与 03 并行）
└── 03 测试/迁移基线
      └── 04 模型/ADR
            └── 05 库存底座迁移
                  ├── 06 MARC 管线
                  │     └── 07 馆配采购/批次/到货
                  │           └── 08 馆配履约/应收
                  └── 09 零售价格/订单/退换（可与 07/08 并行）
                        └── 10 结算/分账/对账
                              └── 11 验收/试点
                                    └── 12 切读/迁移/运行手册
```

**Parallelizable**：
- Group A：Step 02 与 Step 03。
- Group B：Step 09 与 Step 07/08（前提：Step 05 完成；文件不重叠时）。
- Group C：Step 06 的 MARC 适配器与 Step 05 的迁移脚本可不同人并行，但 schema 变更串行。

## Progress Log

| Step | Status | Notes |
|------|--------|-------|
| 01 | [ ] | 等 Owner 确认路线与 D1–D4 |
| 02 | [ ] | P0 原型已有，待加 projectId + 审批聚合 + group goal |
| 03 | [ ] | 现有无测试/无 migrations |
| 04 | [ ] | 待架构位评审 |
| 05 | [ ] | 最危险步骤，先 staging |
| 06 | [ ] | 依赖 MARC 来源 |
| 07 | [ ] | 依赖试点客户 |
| 08 | [ ] | 可与 09 并行 |
| 09 | [ ] | 可与 07/08 并行 |
| 10 | [ ] | 依赖 07/08/09 |
| 11 | [ ] | 验收位只读判定 |
| 12 | [ ] | 切读前必须 0 差异 |

## Review Log

- **2026-11-26**：作者自检，对照 anti-patterns 检查了 mega-step、隐式依赖、模糊退出条件、缺回滚、硬编码路径；已拆出 G0、测试基线、模型、迁移、业务闭环、验收、切读。已按 DS-Bot 0.5.8 补入“审批聚合、三层记忆、阶段证据”三条约束。独立 strongest-model 复审待执行；执行前必须补一次架构位/验收位只读评审。

---

## Appendix A：从鱼鱼 DS-Bot 0.5.8 可借鉴的点

> 已实际拉取源码对比：`@yuyu/plugin-market@0.2.5`（commit `7224e06`）与 `ds-bot@0.5.8`（commit `bc0ce3a`）。本机当前 DSH profile 里的 `ds-bot` 仍是 `^0.3.10`，本计划没有升级安装。完整拆解见 `docs/knowledge/YUYU-DS-BOT-0.5.8-READING.md`。

- **群目标状态机**：`drafting → active → paused → complete/stopped`；每个 stage 有 `acceptance`，`pass` 必须交 `evidence`；全部 pass 才能 complete。对应本项目：每个 Step 的 Exit criteria 不是口头“完成”，必须有文件/测试/对账证据。
- **三层记忆**：Bot memory 放通用方法，Group memory 放项目事实，Team memory 放全局规则；群记忆只在群内可见。对应多项目：公共岗位不持有项目价格/库存/客户，项目事实只进项目群。
- **审批/提问聚合**：隐藏群 Session 会吞掉 DSH 原生审批卡；DS-Bot 自己接 `approval/request`，并和自己的单聊卡赛跑。对应 P0：待确认中心要同时收 `question + approval`，不能只收问题。
- **交接全文落文件**：超过 2000 字的结果写 `handoff-results/`，state 只留摘要，送达后才删。对应 `taskctl`：回执全文落盘 + sha256，复审读原件。
- **上下文管家**：独立小模型判断“继续干→checkpoint”还是“到停点→handoff note”；旧 part 进 FTS5 索引，不简单截断。对应长项目：每个 Step 结束写 checkpoint + 下一步 handoff。
- **单写者与热重载**：`state.lock` 防两个 DSH 同时写；热重载 `adoptLiveWork()` 接回在跑任务。对应 DSH 运维：不要同时开两个窗口写同一 `bot/` 数据。
- **私有 Bot 的边界**：它能关工具读取、检查路径、外发审批，但 shell 仍可读账号可读文件；不是硬隔离。敏感项目要用独立 OS 用户/容器。
- **安装/更新**：装与启用分离、更新只提示不自动装、校验 DSH 版本。对应岗位注册：`installed / disabled / enabled`，停用保留 ID。
- **不建议抄**：50 个 host 模块的厚度、群聊当项目管理系统、私有 Bot 当安全边界、网页版 GPT 自动化。

## Appendix B：GPT 审稿通道的使用边界

- **推荐**：用已安装的 `dsh-chatgpt-plan@0.1.4`，走官方 Sign in with ChatGPT；provider 为 `codex-plan`。它不消耗 OpenAI API Key 额度，但消耗 ChatGPT 方案内 Work/Codex 用量；应用周限额只是上限，不是独立额度池。
- **可以**：人工把脱敏后的架构问题、PRD、测试清单粘进去，作为第二意见；结果手工粘回 `Review Log`，标 `gpt-web` 或 `codex-plan`。
- **不可以**：抓 `chatgpt.com` 网页接口、自动提交、自动绕过验证码/限额；把客户数据/密钥/订单数据粘进去；把它的回答直接当验收证据。
- **原因**：网页版没有稳定的自动接口；登录态、限流、会话、条款解释都会变；方案额度会与 Web/Codex 共享，撞限后重试不会恢复。
- **结论**：GPT 是受控审稿位，不是生产 worker；自动流水线仍用 MiniMax/DeepSeek 或官方 API。具体落地见 `../DSH-OPS/PLAN-DSH-OPS-01.md` 与 `../DSH-OPS/PRD-REVIEW-PROMPT.md`。

---

## Operational References

### Plan Mutation

- **Split**：Step N → Na/Nb；更新依赖图，在 Progress Log 记原因。
- **Insert**：用字母后缀（05a），不重排全表；新步骤必须能冷启动。
- **Skip**：标 `[SKIP]` + 原因，不删除。
- **Reorder**：只在依赖图允许时做；确认没有步骤读取后置步骤的产物。
- **Abandon**：标 `## Status: ABANDONED — 原因`，保留文件。
- **Scope change**：影响 >50% 剩余步骤时，先问 Owner 是继续变异还是新开计划。

### Resumption

1. 读本文件的目标、约束、不变量、依赖图。
2. 读 Progress Log，找最后一个 `[x]` 和 `[>]`。
3. 若 `[>]`，按 Exit criteria 核对文件/数据库状态，未达标则继续。
4. 读 Review Log，避免重试已知失败。
5. 从第一个 `[ ]` 或 `[>]` 继续，不重跑 `[x]`/`[SKIP]`。
