# LIB-G0-03 合同落盘证据（attempt A01）

- 采样时刻：2026-11-27 06:16（Asia/Taipei）
- 执行：谷粒·架构（dsh-agent），只写 `docs/projects/LIBRETAIL/`，未改 `book-wholesale` 任何文件、未连库、未迁移
- 结论：合同正文已落盘，**状态为「待 Owner 签」，未生效**；D1–D4 只给方向假设与锁死代价，未锁口径

## 1) 交付文件（三数）

| 文件 | bytes | lines | sha256 |
|---|---|---|---|
| `docs/projects/LIBRETAIL/CONTRACT-01.md` | 14750 | 198 | CCADDE464A7A9F16B75F987598F3F8253C99C9059D3046DBA1145D55C9294E66 |
| `docs/projects/LIBRETAIL/CONTRACT.md` | 3977 | 51 | 4BCD1F4D2D262EF6BFB1849B2A2D3FDE705EC6C299ABF3251FB7A5ABF896DBD8 |

## 2) 命令与输出

```
Get-FileHash -Algorithm SHA256 docs\projects\LIBRETAIL\CONTRACT-01.md docs\projects\LIBRETAIL\CONTRACT.md
CCADDE464A7A9F16B75F987598F3F8253C99C9059D3046DBA1145D55C9294E66  CONTRACT-01.md
4BCD1F4D2D262EF6BFB1849B2A2D3FDE705EC6C299ABF3251FB7A5ABF896DBD8  CONTRACT.md

python scripts/taskctl.py contract --project LIBRETAIL
[OK] 合同已存在（未改动）: docs/projects/LIBRETAIL/CONTRACT.md
```

## 3) 静态核对来源（写合同的依据，均为只读读取）

| 事实 | 来源 | 采样时刻 |
|---|---|---|
| `schema.prisma` 647 行 / 31120 B；`prisma/migrations` 不存在；`book-server/src` 无 marc / library / inventory-pool 模块 | `D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma` | 2026-11-27 06:13 |
| `PurchaseOrder`(450–481 行)、`PurchaseOrderItem`(559–584 行) 均无 `order_type`、无 `batch_no` | 同上 | 2026-11-27 06:13 |
| `PurchaseReceiptItem`(627–646 行) 只有 `expectedQty`/`receivedQty`，不记批次号 | 同上 | 2026-11-27 06:13 |
| `Book.stockQty` 是单整数（216 行），无库存池/流水 | 同上 | 2026-11-27 06:13 |
| `book.isbn` 只有 `idx_isbn` 索引（230 行），无唯一约束；唯一约束只在 `supplier_catalog(supplierId, isbn)` | 同上 | 2026-11-27 06:13 |
| 本机无 `mysql` / `mysqldump` 客户端；`robocopy` 在 PATH | `Get-Command` | 2026-11-27 06:13 |
| 三处 `node_modules` 均不存在；无 prisma CLI | `Test-Path` | 2026-11-27 06:13 |
| 活库 192.168.2.228:63307 不通；本机 192.168.2.200 | `evidence/LIB-G0-01/A01/g0-facts.md`、谷粒·产品采样 | 2026-11-27 06:11 / 06:14 |
| `book-wholesale` 无 `.git` | `Test-Path` = False | 2026-11-27 06:13 |

## 4) 本次未做（NOT_RUN）

- 未连活库取表行数、库存汇总、采购/到货样本：地址不通（U3）。
- 未执行 4.4 的 mysqldump/mysql 备份与恢复：本机无客户端（U5）。
- 未执行 4.3 的 `npx prisma db push`：`node_modules` 与 prisma CLI 均不存在（U6）；且该命令会 DROP 新增表，只允许 staging 演练，生产须 Owner 明确确认。
- 未产出 `review.json`：需独立复审者出具，写审同模型不算复审（U9）。
- 未改 `book-wholesale` 任何文件，未 `git init`，未打快照（B1 待 Owner）。

## 5) 合同要点摘要

- 七段齐：目标／不做／验收／回滚／写集／D1–D4 方向与锁死代价／未核事项。
- 回滚写成命令：`robocopy` 快照还原 + `prisma db push` 结构回退 + `mysqldump`/`mysql` 备份恢复；**未出现「回滚 migration」**（无 migrations 目录，无此动作）。
- D1–D4 均为方向假设，标「待 Owner 签」，并各附锁死代价；未锁口径。
- 写集按角色互斥；`book-wholesale/**` 本轮任何人不得写。
