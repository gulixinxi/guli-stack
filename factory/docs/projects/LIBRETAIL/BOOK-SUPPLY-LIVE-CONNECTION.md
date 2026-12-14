# book_supply 活库连接复核

> 2026-11-27 08:22 更新：baseline 已完成，`20261127000000_baseline` 已标记 applied，`migrate status` 为 up to date；见 `BASELINE-ACCEPTANCE.md`。本文的“下一步”是 07:16 的连接阶段记录。

- 记录时间：2026-11-27 07:16（Asia/Shanghai）
- 结论：**NAS 已开机，`book_supply` 活库只读连接成功。** 07:10 的“主机不可达”是开机前状态，已被本次复核替代。
- 本次只读：未建表、未改表、未写数据、未执行 migration。

## 1. 连接结果

| 项 | 值 |
|---|---|
| 外部地址 | `192.168.2.228:63307` |
| 容器内端口 | `3306` |
| 容器主机名 | `410014a3c6ab` |
| MySQL 版本 | `9.1.0` |
| 当前用户 | `root@%` |
| 当前库 | `book_supply` |
| 连接方式 | PyMySQL，`SET SESSION TRANSACTION READ ONLY` |

`ping 192.168.2.228` 已恢复，`1ms`，ARP 已有记录；`63307` 和 `5432` 均为 `TcpTestSucceeded=True`。

## 2. 活库结构

| 项 | 数量 |
|---|---:|
| 表 | 24 |
| 字段 | 294 |
| 索引名 | 48 |
| 索引列记录 | 101 |
| 外键 | 41 |

表清单与 Prisma 的 24 个 model 完全对应：

- `book`
- `book_category`
- `price_compare_result`
- `purchase_order`
- `purchase_order_item`
- `purchase_plan`
- `purchase_plan_item`
- `purchase_plan_supplier`
- `purchase_receipt`
- `purchase_receipt_item`
- `quotation`
- `quotation_item`
- `supplier`
- `supplier_api_config`
- `supplier_catalog`
- `supplier_quotation`
- `supplier_user`
- `sys_notification`
- `sys_operation_log`
- `sys_permission`
- `sys_role`
- `sys_role_permission`
- `sys_user`
- `sys_user_role`

## 3. 与 Prisma 的对照

- Prisma model：24
- 活库表：24
- 缺失表：0
- 额外表：0
- 字段：294 / 294
- 字段缺失/额外：0 / 0

结论：**表集合和字段集合已对齐**。索引和 41 个外键已导出到快照，下一步用于核对 `schema.prisma` 中的 `@@index`、`@@unique` 和关系约束。

## 4. 快照

- 文件：`D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\BOOK-SUPPLY-LIVE-SNAPSHOT.json`
- 内容：服务器信息、24 张表、294 个字段、101 条索引列记录、41 个外键
- 载荷 SHA256：`211E2FB3B32F947D6006C7B3D03981E46677BF1433CA8F5664D8C1AD2910597D`
- 用途：baseline migration 和 D2 字段变更的只读基线；不是 migration，也不替代 `prisma db pull`

## 5. 边界与下一步

- 现在可以进入 baseline 阶段，但仍不能直接写业务代码。
- `book-server` 仍无 `node_modules`、无 `prisma/migrations`；需要先装依赖，再做 schema 与活库索引/外键的差异核对。
- 连接使用的是 `root@%`，权限过大且允许任意主机。上线前应新建受限应用账号，root 只保留运维用途。
- 下一步顺序：装依赖 → 核对索引/外键 → 生成 baseline migration 草案 → 再改 D2 字段。
