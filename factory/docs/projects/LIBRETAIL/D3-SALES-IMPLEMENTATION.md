# D3 与销售分配链路实现记录

- 项目：`D:\guli\projects\book-wholesale`
- 数据库：`book_supply`
- 状态：D3 骨架与销售分配主链路已实现
- Git：`bffd00a`（D3/销售功能 `af32eb2`，回滚 `ad89b49`，取消释放 `bffd00a`）
- 迁移：`20261127103000_add_sales_allocation`、`20261127104000_add_marc_record`
- 收口标签：`mvp-close-20261127`

## 1. 本期范围

### D3 书目

- 建 `marc_record` 表
- 20 条 `SAMPLE` 样例：18 条 `READY`、2 条 `MARC_INCOMPLETE`
- 缺 `title` / `author` / `isbn` / `publisher` 任一项即 `MARC_INCOMPLETE`
- `READY` 才能导出；`MARC_INCOMPLETE` 不进导出产物
- 不接真实书目源，不承诺试点 MARC 可下发

### 销售与分配

- `sales_order`：馆配销售单，`draft -> confirmed -> allocated -> shipped`；可取消为 `cancelled`
- `sales_order_line`：数量、价格快照、已分配数量、已出库数量
- `inventory_allocation`：订单行到库存池的分配记录，状态 `ALLOCATED -> OUTBOUND / RELEASED`
- `inventory_pool.allocated_qty`：池占用数量
- 分配时只增加 `allocated_qty`，不写负向流水
- `POST /sales-orders/:id/release`：释放 `ALLOCATED` 记录，归还池占用，订单回到 `confirmed`，可重新分配
- `POST /sales-orders/:id/cancel`：`draft` / `confirmed` / `allocated` 可取消；已分配订单先释放，已出库拒绝
- 出库时同时扣 `balance_qty` 和 `allocated_qty`，写负向 `StockMovement`
- `book.stock_qty` 继续双写，未切读
- 零售出库不开放

## 2. 关键规则

### 分配

- 只允许 `confirmed` 订单分配
- 只从 `ORG-LIB-001 + LIB_BATCH` 池分配
- 按池 `created_at` 先进先出
- 可用量 = `balance_qty - allocated_qty`
- 任一订单行不足时整体回滚，不留下半分配
- 分配并发用 `version` 乐观锁

### 出库

- 只允许 `allocated` 订单出库
- 必须存在 `ALLOCATED` 分配记录
- 扣减前校验池余额、池占用和图书总库存
- 流水幂等键：`OUT:SALES:{orderId}:{lineId}:{allocationId}`
- 成功后分配状态改 `OUTBOUND`，订单行累加 `shipped_qty`，订单改 `shipped`

### 释放与取消

- `release` 只允许 `allocated` 订单；释放全部 `ALLOCATED` 记录，池 `allocated_qty` 归还，订单回 `confirmed`
- `cancel` 允许 `draft` / `confirmed` / `allocated`；`allocated` 先释放再取消，`shipped` 拒绝
- 释放和取消都不写 `StockMovement`，`book.stock_qty` 不变
- 分配、释放、出库都校验订单状态和池 `version`，状态已变化则回滚报错
- 重复 `release` / 重复 `cancel` 返回“状态不可操作”，不会二次扣减

## 3. 数据结果

- 迁移后活库：32 张业务表 / 371 个业务字段 / 56 个外键
- `marc_record` 20 行：18 `READY`、2 `MARC_INCOMPLETE`
- 销售测试：
  - 入库 10 件，池余额 10、占用 0
  - 分配 6 件后：余额 10、占用 6
  - 释放 4 件后：订单回 `confirmed`、占用 6，`RELEASED` 记录 1 条
  - 再分配 4 件后取消：订单 `cancelled`、占用回 6，取消不写负向流水
  - 已出库订单取消被拒绝
  - 出库 6 件后：余额 4、占用 0、`book.stock_qty` 净增 4
  - 负向流水 `-6`
  - 再下 5 件时分配失败，订单仍 `confirmed`，无半分配
- 测试后销售单、分配、采购入库、批次、测试池和流水已清理
- 当前库存总账：book=9 / pool=9，差异 0；仅保留 2 个 LEGACY 池和 2 条回填流水

## 4. 验收

- `npm run build`：通过
- `prisma migrate status`：7 条 migration，up to date
- D3 样例：`D3_MARC_SAMPLE_PASS`
- 销售分配、释放、取消：`SALES_ALLOCATION_TEST_PASS`
- 机器验收：56/56 `D3_SALES_READY`，见 `docs/projects/DSH-OPS/D3-SALES-ACCEPTANCE.json`

## 5. 未做

- 真实 MARC21 / CNMARC 字段解析与真实书目源
- 库存预占过期
- 零售出库
- 权限隔离和跨组织校验
- `book.stock_qty` 切读

## 6. 回滚

- 脚本：`book-server/prisma/rollback/20261127-D3-SALES-rollback.sql`
- 先停 `/sales-orders/:id/allocate` / `release` / `cancel` / `ship` 和 `/bibliography/samples`
- 备份 `sales_order`、`sales_order_line`、`inventory_allocation`、`marc_record`、`inventory_pool`
- 再按顺序删分配、订单行、订单、MARC，最后删 `inventory_pool.allocated_qty`
