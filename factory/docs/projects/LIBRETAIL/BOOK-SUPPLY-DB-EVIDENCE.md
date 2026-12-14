# book-wholesale 数据库配置与连接证据

> 2026-11-27 07:16 更新：NAS 已开机，`book_supply` 活库只读连接成功。本文第 5 节是 07:10 开机前的历史探测，已被 `BOOK-SUPPLY-LIVE-CONNECTION.md` 替代。

- 记录时间：2026-11-27 07:10（Asia/Shanghai）
- 项目：`book-wholesale`
- 结论：**配置存在，连接对象正确；当前是 NAS 主机不可达，不是配置缺失。**
- 未做任何数据库写入，未执行 migration。

## 1. 应用侧配置

`D:\guli\projects\book-wholesale\book-server\.env` 中存在：

- `DATABASE_URL`：MySQL 协议，指向 `192.168.2.228:63307/book_supply`
- 用户名：`root`
- 密码：已保存，本文不展开
- `PORT=3000`
- `CORS_ORIGIN=http://localhost:5173`

这条配置与 `book-server/prisma/schema.prisma` 的 `provider = "mysql"` 一致。

## 2. Navicat 连接

注册表 `HKCU\Software\PremiumSoft\Navicat\Servers\192.168.2.228`：

| 项 | 值 |
|---|---|
| Host | `192.168.2.228` |
| Port | `63307` |
| UserName | `root` |
| UseSSL | `0` |
| UseSSH | `0` |
| AskPassword | `false` |
| 已保存密码 | 是 |
| ServerVersionStr | `9.1.0` |

对应缓存目录：

`C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db`

缓存中 `book_supply` 的元数据：

- 表：24 张
- 字段：294 个
- `book_supply` 元数据刷新时间：`2026-08-06 21:56:07`

24 张表：

`book`、`book_category`、`price_compare_result`、`purchase_order`、`purchase_order_item`、`purchase_plan`、`purchase_plan_item`、`purchase_plan_supplier`、`purchase_receipt`、`purchase_receipt_item`、`quotation`、`quotation_item`、`supplier`、`supplier_api_config`、`supplier_catalog`、`supplier_quotation`、`supplier_user`、`sys_notification`、`sys_operation_log`、`sys_permission`、`sys_role`、`sys_role_permission`、`sys_user`、`sys_user_role`

## 3. 与 Prisma 的对照

以 `book-server/prisma/schema.prisma` 解析：

- Prisma model：24 个
- 映射后的表：24 张
- 标量字段：294 个
- 与 Navicat 缓存表对比：**缺失 0、额外 0**
- 与 Navicat 缓存字段对比：**缺失 0、额外 0**

也就是说，截至缓存刷新时间，`schema.prisma` 与 `book_supply` 的表和字段是对齐的。该缓存可作为历史基线参考，但不能替代活库 `db pull`，因为索引、唯一约束、默认值和字符集仍需活库确认。

## 4. Chat2DB 的情况

Chat2DB 配置在：

`C:\Users\Administrator\.chat2db-community\release\storage\datasource\datasource.json`

现有数据源只有两个：

| 别名 | 类型 | Host | Port | User | Database |
|---|---|---|---|---|---|
| `@192.168.2.228` | PostgreSQL | `192.168.2.228` | `5432` | `gulidata` | `guli_nocobase_v02_iso_test` |
| `@192.168.2.28` | SQL Server | `192.168.2.28` | `1433` | `sa` | 未记录 |

**Chat2DB 中没有 `book_supply` 的 MySQL 数据源。** 桌面上的 Chat2DB 连接的是 GULIERP/NocoBase 的 PostgreSQL 和另一台 SQL Server，不是本项目库。

## 5. 当前连通性

本机地址 `192.168.2.200`，目标 `192.168.2.228`：

- `ping 192.168.2.228`：`Reply from 192.168.2.200: Destination host unreachable`
- `arp -a 192.168.2.228`：`No ARP Entries Found`
- `63307`：`TcpTestSucceeded = False`
- `5432`：`TcpTestSucceeded = False`

两个端口都不通，且没有 ARP 记录，说明不是 MySQL 单服务挂掉，而是目标主机当前不在线或不在同一可达网络。

## 6. 结论与下一步

1. 配置没有问题：`book-server/.env` 和 Navicat 都指向 `192.168.2.228:63307/book_supply`。
2. 当前阻塞是 NAS/主机不可达，不是缺连接串。
3. 先确认 NAS 是否开机、是否在同一网段、是否有防火墙或 VPN 要求。
4. 主机恢复后，优先用 Navicat 做只读连接，执行 `SELECT VERSION()` 和 `SHOW TABLES`，确认 24 张表仍在。
5. 再做 `prisma db pull --preview-feature` 或等价只读核对，确认索引/唯一约束，然后生成 baseline migration 草案。
6. 生产连接不应长期使用 `root`；在进入开发前新建受限应用账号，保留 root 仅用于运维。
