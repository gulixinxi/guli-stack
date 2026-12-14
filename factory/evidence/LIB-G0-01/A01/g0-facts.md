# LIB-G0-01 冻结事实（attempt A01）

- 采样时刻：2026-11-27 06:11（Asia/Taipei）
- 执行：大鱼，只读核对；未改 book-wholesale 任何文件、未连库、未迁移
- 结论先行：G0 五项条件里 **1 项不满足、2 项未做、1 项部分、1 项 UNSET**，G0 未过

## 1）Git 基线

| 对象 | 事实 | 判定 |
|---|---|---|
| `D:\guli\projects\book-wholesale` | `git status` 返回 `fatal: not a git repository`，根目录无 `.git` | **不满足**（无 git 基线） |
| `D:\guli\projects\guli-factory` | `main @ 52cb3e9`；工作树非空：M 6 个（docs/OPERATIONS.md、docs/agents/bots.json、docs/knowledge/BORROW-FROM-YUYU.md、evidence/GULI-LOCAL-011/A06/ledger.jsonl、factory.db、scripts/taskctl.py），?? 20+（code-lab/、runtime/、docs/projects/LIBRETAIL/ 等） | 工厂仓自身不干净 |
| `.env` 跟踪 | 工厂仓无 `.env`（Test-Path False）；book-wholesale 无 git，`.env` 天然不在版本库 | 无泄漏风险，但也无 git 兜底 |

## 2）待改代码库现状

- 路径：`D:\guli\projects\book-wholesale`（book-admin / book-server / portal-web）
- `book-server\prisma\schema.prisma`：31120 字节；`prisma\migrations` **不存在**
- `book-server\src` 模块：auth、books、categories、common、comparisons、notifications、prisma、purchase-orders、purchase-plans、purchase-receipts、quotations、roles、scheduler、supplier-api-configs、supplier-catalogs、supplier-users、suppliers、users —— **无 library / marc / inventory-pool 模块**
- `book-server\.env`：存在，301 字节；内容未读取、未落盘

## 3）备份

| 对象 | 路径 | 大小 | sha256 |
|---|---|---|---|
| bots 配置 | `D:\guli\backups\dsh-libretail-20261126-2001\bots-final.json` | 3497 B | 308ABB4AC53351C4DC55920FF68FD0A9273CBF097F021BCACCAADC93152B25B1 |
| DSH state | `D:\guli\backups\dsh-libretail-20261126-2001\state-final.json` | 55045 B | B1454A612B0AA9015549B726A0EAD1C59C7B7056DBCB993BDA53838B993CEE6C |

- 该备份**只含 DSH 配置**，不含 book-wholesale 代码、不含数据库
- 代码备份 **NOT_RUN**；DB 备份 **NOT_RUN**；恢复命令 **未写**
- 注：G0 要求「备份路径、sha256、恢复命令已记录」，当前最多算 1/3

## 4）决策单

- 路径：`docs\projects\LIBRETAIL\决策单-路线-01.md`
- 大小 3308 B，sha256 `3336ACFE3E368C7A59587CA7E525CC79A0B8DB4C525009C34FE1C6F3724C7DD4`
- 状态：**待 Owner 确认，未锁口径**；D1–D4 四个待定项未拍

## 5）试点状态

**UNSET**。依据：路线未锁（决策单待确认）、CONTRACT 未签、D1–D4 无方向；不宣称试点已开。

## 6）G0 出口判定（对照 stage acceptance）

1. git status 为空且 .env 未跟踪 —— **不满足**：book-wholesale 无 git；工厂仓有未提交改动
2. BASELINE 有表行数、库存汇总、采购/到货样本 —— **未做**（交 LIB-G0-02 产品）
3. CONTRACT 已签且 D1–D4 有方向 —— **未做**（交 LIB-G0-03 架构，D1–D4 等 Owner）
4. 备份路径、sha256、恢复命令已记录 —— **部分**：仅 DSH 配置有 sha256，代码与 DB 无备份、无恢复命令
5. 试点 SET 或 UNSET —— **UNSET**（已按此记录）

## 7）需要 Owner 拍的（卡 G0 出口）

- **B1** book-wholesale 无 git：给目录打快照（robocopy + sha256 清单）当基线，还是 `git init` 建仓？建议快照，不动客户项目结构。
- **B2** D1–D4 方向：按决策单里的建议方向定，还是逐条改？
- **B3** 试点 SET/UNSET：确认前保持 UNSET。
