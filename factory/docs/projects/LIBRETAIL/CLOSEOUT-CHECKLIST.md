# 馆配 / 零售后端收口清单

- 项目：`D:\guli\projects\book-wholesale`
- 收口日期：2026-11-27
- 收口目标：后端主链路可冻结、可验收、可回滚；不等于生产上线
- 冻结标签：`mvp-close-20261127`
- 收口提交：`bffd00a`
- 机器验收：56/56 `D3_SALES_READY`

## 1. 已完成

| 项 | 状态 | 证据 |
|---|---|---|
| 独立 `book-wholesale` 架构 | 完成 | 独立库 `book_supply`，不与 GULIERP 共用 |
| D2 采购单类型 / 预留批次号 | 完成 | migration `20261127090000`、`20261127091500` |
| `LibraryBatch` 与分批收货 | 完成 | migration `20261127094500`；分批冒烟 10=4+6 |
| 库存池 / 流水 / LEGACY 回填 | 完成 | migration `20261127100000`；book=9 / pool=9 |
| 收货双写池与总库存 | 完成 | `purchase-receipts.service.ts`；`INVENTORY_TEST_PASS` |
| 馆配按批次出库 | 完成 | `POST /inventory/outbound`；余额不足、重复幂等键均拒绝 |
| D3 MARC 样例骨架 | 完成 | migration `20261127104000`；20 条，18 READY / 2 INCOMPLETE |
| 销售订单创建 / 确认 / 分配 / 出库 | 完成 | migration `20261127103000`；`SALES_ALLOCATION_TEST_PASS` |
| 销售取消 / 分配释放 | 完成 | `POST /sales-orders/:id/release`、`/:id/cancel`；占用归还，不写负向流水 |
| 状态与并发校验 | 完成 | 订单状态条件更新 + 池 `version` 乐观锁 |
| 回滚脚本 | 完成 | D2、库存、D3/SALES 三份 |

## 2. 本次新增验收点

1. 分配 6 件后，池余额 10 / 占用 6。
2. 再分配 4 件后释放，订单回 `confirmed`，占用回 6，分配记录 `RELEASED`。
3. 再分配 4 件后取消，订单 `cancelled`，占用回 6，取消不产生 `StockMovement`。
4. 已出库订单取消被拒绝。
5. 出库 6 件后，池余额 4 / 占用 0，`book.stock_qty` 同步减 6。
6. 再下 5 件分配失败，订单仍 `confirmed`，无半分配。
7. 测试后业务表清零，库存总账 book=9 / pool=9 / movement=9。

## 3. 不阻塞本次收口的 P1

- 接口权限和组织隔离
- 馆配 / 零售前端页面或静态仿真页
- 真实 MARC21 / CNMARC 书目源
- 预占过期
- 零售出库
- `book.stock_qty` 切读
- 受限应用账号 `book_app` / `book_migrator`

## 4. 验收命令

```powershell
cd D:\guli\projects\book-wholesale\book-server
npm run build
node D:\guli\projects\guli-factory\scripts\test-sales-allocation.js
python D:\guli\projects\guli-factory\scripts\verify-d3-sales.py
node D:\guli\projects\guli-factory\scripts\check-d3-sales.mjs
```

## 5. 回滚

- 先停 `sales-orders` 的 allocate / release / cancel / ship
- 备份 `sales_order`、`sales_order_line`、`inventory_allocation`、`inventory_pool`
- 执行 `book-server\prisma\rollback\20261127-D3-SALES-rollback.sql`
- 回滚后再核对 `book.stock_qty` 与 `inventory_pool.balance_qty`，差异必须为 0

## 6. 结论

后端主链路已收口，可以冻结；前端预览、权限、真实书目源和零售出库留到下一阶段，不阻塞当前验收。
