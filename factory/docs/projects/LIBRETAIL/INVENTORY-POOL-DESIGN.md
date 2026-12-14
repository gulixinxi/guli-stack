# 库存池与库存流水设计（D2 后续）

- 项目：`D:\guli\projects\book-wholesale`
- 数据库：`book_supply`（MySQL 9.1）
- 状态：设计已定，进入实现
- 关联：`D1-D4-CONFIRMATION.md`、`DEC-052`、`PRD-PILOT-01.md` §5.2 / §6.1

## 1. 现状与问题

`book-wholesale` 当前只有采购链路，没有组织、销售订单和库存池。收货确认时只做两件事：

1. `purchase_order_item.received_qty` 累加；
2. `book.stock_qty` 直接累加。

`LibraryBatch` 只记录到货元数据，没有批次余额、库存流水和出库扣减。问题有三个：

- 同一 ISBN 的馆配批次和零售库存没有分池，无法证明“不互调”；
- 没有流水，余额无法对账；
- `book.stock_qty` 是唯一库存真相，无法按批次追溯。

## 2. 本期边界

本期只做“库存池 + 库存流水 + 收货入池 + 馆配出库扣减”的最小闭环，不新建销售订单模块。

- 收货：图书馆配入 `LIB_BATCH` 池，零售入 `RETAIL` 池。
- 出库：只开放馆配按 `batch_id` 扣减；零售出库按 `D-RETAIL-OUTBOUND-SCOPE = A` 继续不做。
- 组织：只建 `organization` 表和两个固定组织，不建组织管理界面。
- 双写：`book.stock_qty` 继续保留并同步增减，作为迁移期旧读路径。
- 分配：不做自动批次分配；出库必须显式传 `batchId`。

## 3. 表设计

### 3.1 `organization`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `BIGINT UNSIGNED` PK | 自增 |
| `code` | `VARCHAR(50)` 唯一 | `ORG-LIB-001` / `ORG-RETAIL-001` |
| `name` | `VARCHAR(100)` | 组织名 |
| `channel` | `VARCHAR(32)` | `LIBRARY` / `RETAIL` |
| `status` | `VARCHAR(32)` 默认 `ACTIVE` | 状态 |
| `created_at` / `updated_at` / `deleted_at` | `DATETIME(0)` | 时间 |

初始数据：

- `ORG-LIB-001`，图书馆配池；
- `ORG-RETAIL-001`，零售池。

### 3.2 `inventory_pool`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `BIGINT UNSIGNED` PK | 自增 |
| `pool_key` | `VARCHAR(160)` 唯一 | 应用生成，解决 MySQL 唯一索引不拦多个 NULL |
| `book_id` | `BIGINT UNSIGNED` 非空 | 图书 |
| `org_id` | `BIGINT UNSIGNED` 非空 | 组织 |
| `pool_type` | `VARCHAR(32)` 非空 | `LIB_BATCH` / `RETAIL` / `LEGACY` |
| `batch_id` | `BIGINT UNSIGNED` 可空 | 馆配批次；零售和 LEGACY 为空 |
| `balance_qty` | `INT` 默认 0 | 当前余额 |
| `version` | `INT` 默认 0 | 乐观锁版本 |
| `created_at` / `updated_at` | `DATETIME(0)` | 时间 |

`pool_key` 规则：

`{bookId}:{orgId}:{poolType}:{batchId 或 NONE}`

唯一键：

- `uq_inventory_pool_pool_key(pool_key)`
- 普通索引：`book_id`、`org_id`、`batch_id`

外键：

- `book_id -> book.id ON DELETE RESTRICT`
- `org_id -> organization.id ON DELETE RESTRICT`
- `batch_id -> library_batch.id ON DELETE RESTRICT`

### 3.3 `stock_movement`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `BIGINT UNSIGNED` PK | 自增 |
| `pool_id` | `BIGINT UNSIGNED` 非空 | 库存池 |
| `qty_delta` | `INT` 非空 | 正数入库、负数出库 |
| `ref_type` | `VARCHAR(32)` 非空 | `PURCHASE_RECEIPT` / `LIBRARY_OUTBOUND` / `BACKFILL` |
| `ref_id` | `VARCHAR(64)` 非空 | 单据 ID 或逻辑引用 |
| `idempotency_key` | `VARCHAR(128)` 唯一 | 幂等键 |
| `actor_id` | `BIGINT UNSIGNED` 可空 | 操作人；回填时为空 |
| `created_at` | `DATETIME(0)` | 时间 |

幂等键：

- 收货：`IN:{receiptId}:{receiptItemId}`
- 出库：调用方传入；建议 `OUT:{refType}:{refId}:{bookId}`
- 回填：`BACKFILL:{bookId}:LEGACY`

## 4. 收货入池规则

确认入库时，在现有事务内追加：

1. 图书馆配创建 `LibraryBatch` 后，对每个有 `book_id` 的入库行：
   - 组织 `ORG-LIB-001`
   - 池类型 `LIB_BATCH`
   - `batch_id = LibraryBatch.id`
   - `qty_delta = 本行 received_qty`
2. 零售单不创建批次：
   - 组织 `ORG-RETAIL-001`
   - 池类型 `RETAIL`
   - `batch_id = null`
3. 每个入库行写一条 `StockMovement`，幂等键 `IN:{receiptId}:{itemId}`。
4. `inventory_pool.balance_qty` 增加；`book.stock_qty` 同步增加。
5. 同一事务失败则整体回滚，不出现“池加了、总库存没加”。

## 5. 出库扣减规则

本期只做馆配出库：

- 必填：`bookId`、`batchId`、`quantity`、`refType`、`refId`、`idempotencyKey`
- 订单类型必须是 `LIBRARY`
- 找不到 `LIB_BATCH` 池或余额不足，返回 400，不改余额、不写流水
- 成功时：
  - `balance_qty -= quantity`
  - `version += 1`
  - 写一条 `qty_delta = -quantity` 的 `StockMovement`
  - `book.stock_qty -= quantity`

零售出库继续拒绝，返回“本期不支持零售出库”。

## 6. 迁移、回填、切读顺序

### 第 1 步：建表

- migration：`20261127100000_add_organization_inventory_pool`
- 建 `organization`、`inventory_pool`、`stock_movement`
- 插入两个固定组织
- 不动 `book.stock_qty`

### 第 2 步：回填 LEGACY 池

脚本：`scripts/backfill-inventory-pools.js`

- 对每个 `book.stock_qty > 0` 的书，建 `ORG-LIB-001 + LEGACY` 池
- 余额 = 当前 `book.stock_qty`
- 写 `StockMovement(ref_type=BACKFILL, qty_delta=stockQty)`
- 幂等键 `BACKFILL:{bookId}:LEGACY`
- 回填前备份 `book.id / stock_qty`

验收：所有 `LEGACY` 池余额合计 = 所有图书 `stock_qty` 合计。

### 第 3 步：代码双写

- 收货确认同时写 `inventory_pool`、`stock_movement` 和 `book.stock_qty`
- 旧读路径继续读 `book.stock_qty`
- 新增出库接口写池余额和负向流水

### 第 4 步：切读

本期不切。等完成以下条件后再切：

- 收货双写连续对账无差异；
- 出库扣减与订单状态一致；
- `SUM(inventory_pool.balance_qty) = SUM(book.stock_qty)`；
- 回滚演练通过。

## 7. 回滚

- 代码回滚：先停用新出库接口，再回滚收货双写。
- 数据回滚：不删 `book.stock_qty`；`inventory_pool` / `stock_movement` 保留为审计。
- 建表回滚：确认新表无业务数据后，按顺序 `DROP TABLE stock_movement`、`inventory_pool`、`organization`。
- 回填清理：只删 `ref_type=BACKFILL` 的流水，再删 `LEGACY` 池；必须先备份。

## 8. 仍未做

- 销售订单、订单分配、自动批次选择；
- 零售出库；
- 库存预占和释放；
- 批次余额不足的订单状态机；
- 组织权限与跨组织隔离。
