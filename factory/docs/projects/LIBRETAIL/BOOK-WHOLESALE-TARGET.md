# 架构归属确认：独立 book-wholesale

- 记录编号：`TARGET-BOOK-WHOLESALE-20261127`
- 确认人：Owner
- 确认时间：2026-11-27 06:58（Asia/Shanghai）
- 状态：`TARGET_CONFIRMED_BASELINE_NOT_READY`

## 1. 结论

LIBRETAIL 馆配/零售试点**继续做独立的 `book-wholesale`**，不并入 GULIERP。

| 项 | 结论 |
|---|---|
| 代码底座 | `D:\guli\projects\book-wholesale` |
| 后端 | `book-server`，NestJS + Prisma |
| 数据库 | **MySQL** `192.168.2.228:63307/book_supply` |
| 前端 | `book-admin`、`portal-web` |
| 不动的项目 | `D:\guli\projects\guli-platform`（GULIERP，.NET 10 + PostgreSQL） |
| 不用数据库 | NAS 上的 PostgreSQL `192.168.2.228:5432` |

## 2. 为什么不是 GULIERP

- GULIERP 在 `guli-platform`，技术栈是 .NET 10 + Vue 3 + PostgreSQL，含 ERP/CRM 模块。
- `book-wholesale` 是独立的图书供应链平台，技术栈是 NestJS + Prisma + MySQL。
- 两者的代码、数据库、迁移体系都不同。继续做 `book-wholesale` 就不能把 GULIERP 的 Postgres schema 或 ERP 模块直接搬过来。

## 3. 当前基线状态

`book-wholesale` 目前还不是可开发状态：

- 根目录没有 `.git`，没有版本基线。
- `book-server` 没有 `prisma/migrations`。
- `book-server` 没有 `node_modules`，未安装依赖。
- 活库 `192.168.2.228:63307` 当前从本机连不通。
- `schema.prisma` 有 24 个 model，源码 18 个模块；没有 library / MARC / inventory-pool 模块。

所以可以继续做，但必须先补基线，不能直接写业务代码。

## 4. PRD 与已确认口径

- `PRD-PILOT-01.md` 保留，状态仍是 `DRAFT_FOR_GPT_REVIEW`；它的事实源本来就是 `book-wholesale`，不需要改写成 GULIERP。
- D1 `不允许互调`、D4 `同一开票主体` 继续有效。
- D2 的 `order_type` / `batch_no` 只能落在 `book-server/prisma/schema.prisma` 和 MySQL，不能写 GULIERP 的 EF Core/PostgreSQL 迁移。
- D3 的书目适配器只针对 `book-wholesale`，与 GULIERP 的 MDM/MARC 无关。

## 5. 开发前必须做的四件事

1. **建基线**：给 `book-wholesale` 做只读快照或 `git init`，记录文件级 SHA256；没有基线不写代码。
2. **恢复数据库**：把 `192.168.2.228:63307` 的 MySQL 打通，或拿到只读表结构导出。
3. **装依赖**：在 `book-server` 执行依赖安装，先跑 `prisma validate`，确认 schema 能解析。
4. **对 schema**：用活库或导出结构对 `schema.prisma` 做差异核对，生成 baseline migration 草案；先不 apply。

## 6. 边界

- 不改 GULIERP 的任何代码、数据库和配置。
- 不把 NAS PostgreSQL 当成 `book-wholesale` 的库。
- 没有 Git 基线、没有 migration、没有活库连接前，不写 LIBRETAIL 业务代码。
- 下一步先做基线快照和 MySQL 连通性，不是直接做 D2 迁移。
