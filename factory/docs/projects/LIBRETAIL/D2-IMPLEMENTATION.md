# D2 采购单类型、批次号与分批入库：实现记录

- 记录编号：`D2-IMPLEMENTATION-20261127`
- 时间：2026-11-27 08:45（Asia/Shanghai）
- 项目：`D:\guli\projects\book-wholesale`
- Git：`main`，最终提交 `1275b0d`（负例校验 `cb988f5`、批次 `af0e121`、字段 `cd1d376`），baseline 标签 `baseline-20261127`
- 数据库：`book_supply`（MySQL 9.1，内网 `192.168.2.228:63307`，连接串在 `book-server/.env`）
- 结论：D2 的采购单字段、`LibraryBatch`、分批收货绑定、查询展示和负例隔离已完成；库存真相仍待后续。

## 1. 字段口径

| 对象 | 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|---|
| `purchase_order` | `order_type` | `VARCHAR(32)` | 否 | `LIBRARY` | 只允许 `LIBRARY` / `RETAIL`，应用层校验 |
| `purchase_order` | `batch_no` | `VARCHAR(64)` | 是 | `NULL` | 首批基准号；普通索引；不设跨供应商唯一约束 |
| `library_batch` | `batch_no` | `VARCHAR(64)` | 否 | 无 | 实际批次号，全局唯一 |
| `library_batch` | `receipt_id` | `BIGINT UNSIGNED` | 否 | 无 | 一张入库单对应一条批次，唯一 |
| `library_batch` | `total_qty` | `INT` | 否 | `0` | 本批入库数量 |

命名取舍：

- `order_type` 没有使用 MySQL `ENUM`，按命名规范用 `VARCHAR(32)` + 应用层枚举；后续加类型不重建 ENUM。
- `LibraryBatch` 表名、字段名、索引名均为小写 `snake_case`。
- `library_batch.batch_no` 唯一索引 `uq_library_batch_batch_no`；`receipt_id` 唯一索引 `uq_library_batch_receipt_id`。
- 查询索引：`idx_library_batch_purchase_order_id`、`idx_library_batch_supplier_id`、`idx_library_batch_status`。

## 2. 分批口径

- 图书馆配**支持分批到货**：一张采购单可以对应多条 `LibraryBatch`，一张已确认入库单对应一条批次。
- 第一批使用 `purchase_order.batch_no` 作为基准号；没有预留号时用 `B-{order_no}`。
- 后续批次在基准号后加 `-02`、`-03`；第一批不加后缀。
- `purchase_order.batch_no` 只保留首批基准号，不表示“整单只有一个批次”；完整批次列表查 `library_batch`。
- 部分入库后采购单状态为 `receiving`；全部入库后为 `completed`。
- 零售采购 `RETAIL` 不生成 `LibraryBatch`。

## 3. 迁移

| 迁移 | 作用 | 状态 |
|---|---|---|
| `20261127090000_add_purchase_order_type_batch_no` | 增加 `batch_no`、`order_type` 和批次索引 | applied |
| `20261127091500_alter_purchase_order_order_type_varchar` | 将 `order_type` 从初版 ENUM 收敛为 `VARCHAR(32)` | applied |
| `20261127094500_add_library_batch` | 建 `library_batch` 表、唯一索引、查询索引和 3 个外键 | applied |

活库事实：

- 业务表 25 张；业务字段 306 个；外键 44 个。
- `purchase_order` 当前 0 行，`library_batch` 冒烟清理后 0 行。
- `_prisma_migrations` 共 4 条；后三条 D2 迁移 `applied_steps_count=1`。
- `prisma migrate status`：`Database schema is up to date!`

## 4. 应用层改动

- `prisma/schema.prisma`
  - `PurchaseOrder.orderType String @default("LIBRARY") @map("order_type") @db.VarChar(32)`
  - `PurchaseOrder.batchNo String? @map("batch_no") @db.VarChar(64)`
  - `PurchaseOrder.libraryBatches LibraryBatch[]`
  - `PurchaseReceipt.libraryBatch LibraryBatch?`
  - `LibraryBatch`：`batchNo`、`purchaseOrderId`、`receiptId`、`supplierId`、`totalQty`、`receivedAt`、`status`
- `src/purchase-orders/purchase-order-type.enum.ts`
  - 应用层 `PurchaseOrderType`：`LIBRARY` / `RETAIL`
- `purchase-orders` DTO
  - 计划拆单可带 `batchNo`
  - 直接建单可带 `orderType`、`batchNo`；不传 `orderType` 按 `LIBRARY`
  - 草稿单可改 `batchNo`
  - 列表可按 `orderType`、`batchNo` 筛选
- `purchase-orders.service.ts`
  - 计划单固定 `orderType=LIBRARY`
  - 直接单 `orderType=dto.orderType ?? LIBRARY`
  - 详情返回 `libraryBatches`
- `purchase-receipts.service.ts`
  - 确认入库时，图书馆配单在事务内创建 `LibraryBatch`
  - `totalQty` 取本张入库单实际入库数量之和
  - 首批回填 `purchase_order.batch_no`；后续批次按 `-02` 递增
  - 列表、详情、订单入库信息都返回批次号
  - 部分入库保留 `receiving`，全部入库切 `completed`

## 5. 冒烟结果

脚本：`D:\guli\projects\guli-factory\scripts\test-d2-batch.js`
证据：`D2-BATCH-SMOKE.json`

场景：图书馆配采购单数量 10，先入库 4，再入库 6。

结果：

- 第一批 `batchNo` = `B-D2-T-…`，`totalQty=4`
- 第二批 `batchNo` = `B-D2-T-…-02`，`totalQty=6`
- 第一次确认后订单状态 `receiving`
- 第二次确认后订单状态 `completed`
- 订单行 `receivedQty=10`
- `purchase_order.batch_no` 保持首批基准号
- 清理后 `purchase_order`、`purchase_receipt`、`library_batch` 均无测试残留

## 5.1 负例结果

脚本：`D:\guli\projects\guli-factory\scripts\test-d2-negative.js`
证据：`D2-NEGATIVE.json`

已通过 6 项：

- 非法 `orderType` 的入库确认被拒绝，返回“采购单类型非法”
- 拒绝后入库单保持 `draft`
- 拒绝后不创建 `LibraryBatch`
- 拒绝后库存不变
- 同一 ISBN 的两张图书馆配单分别绑定自己的批次
- 两张单批次号不重复

其中“同 ISBN 双单”测试用于证明收货不按 ISBN、书名或供应商猜批次归属。

## 6. 后续状态

- `Book.stockQty` 已与 `InventoryPool + StockMovement` 双写；现有库存已回填到 `LEGACY` 池，总账差异 0。
- 馆配出库已支持按 `batchId` 扣减；零售出库仍未做。
- 销售订单、自动批次分配、库存预占仍未做。
- 设计见 `INVENTORY-POOL-DESIGN.md`。

## 7. 回滚

- 脚本：`book-server/prisma/rollback/20261127-D2-rollback.sql`
- 顺序：先备份 `library_batch` / `purchase_order`，再 `DROP TABLE library_batch`，再删索引，再删两列。
- 风险：删除会丢失批次和采购类型数据；生产回滚必须先备份。
- 回滚后需人工处理 `_prisma_migrations` 记录，不应直接改历史迁移文件。

## 8. 验收

- `npx prisma validate`：通过
- `npx prisma generate`：通过
- `npm run build`：通过
- `npx prisma migrate status`：`Database schema is up to date!`
- 分批冒烟：`D2_BATCH_SMOKE_PASS`
- 负例隔离：`D2_NEGATIVE_PASS`（6 项）
- 机器验收：62/62 `D2_READY`，见 `docs/projects/DSH-OPS/D2-ACCEPTANCE.json`
