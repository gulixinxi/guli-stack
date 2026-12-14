# LIB-G0-02 BASELINE 证据（attempt A01）

- 任务：`LIB-G0-02`（写 BASELINE：表行数、库存汇总、采购/到货样本）
- projectId：`LIBRETAIL`
- 采样时刻：2026-11-27 06:13–06:15（Asia/Taipei）
- 执行：谷粒·产品；只读，未改 `book-wholesale`，未连库，未写库

## 交付物

| 文件 | bytes | 行数 | sha256 |
|---|---|---|---|
| `docs/projects/LIBRETAIL/BASELINE-01.md` | 22252 | 367 | `ED64527D5FD2544AD9D4BD5A560895A72CE033F2ECAACF9C6E41769538C3F455` |
| `evidence/LIB-G0-02/A01/baseline-evidence.md` | 本文件 | — | — |

## 只读来源（三数）

| 文件 | bytes | 行数 | sha256 |
|---|---|---|---|
| `D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma` | 31120 | 647 | `E766E573D73E3DBB66C184639974E4666ADFD0B542D8B48D8319435C1A0FE2C5` |
| `D:\guli\projects\book-wholesale\book-server\prisma\seed.ts` | 9096 | 266 | `F34B41D3612CEA406ED10A5A3817B14063760E24A5E835839B969EC20CBA9642` |

## 命令与输出（摘要，全文见 BASELINE-01.md §3、§7）

```powershell
# 文件三数
Get-FileHash ... -Algorithm SHA256 ; Get-Item ... | Select-Object Length ; (Get-Content ...).Count
# → schema.prisma 31120 / 647 / E766E573…2C5
# → seed.ts       9096  / 266 / F34B41D3…642

# model / enum 计数
([regex]::Matches($s,'(?m)^model\s+(\w+)\s*\{')).Count   # → 24
([regex]::Matches($s,'(?m)^enum\s+(\w+)\s*\{')).Count    # → 9

# 活库连通性
Test-NetConnection -ComputerName 192.168.2.228 -Port 63307
# → TcpTestSucceeded : False ; PingSucceeded : False
ping -n 2 192.168.2.228
# → Lost = 2 (100% loss)
node $env:TEMP\lib_g0_tcp.js
# → 2026-11-26T22:14:24.506Z ETIMEDOUT after 8000ms to 192.168.2.228:63307

# 本机侧附带阻断
Test-Path 'D:\guli\projects\book-wholesale\book-server\node_modules'   # → False
Test-Path 'D:\guli\projects\book-wholesale\book-server\prisma\migrations'  # → False
Get-Command mysql                                                        # → 无输出（本机无 mysql 客户端）
```

## NOT_RUN 清单

| 项 | 状态 | 原因 |
|---|---|---|
| 24 张表行数 | NOT_RUN | 网络层不可达（ETIMEDOUT） |
| `SUM(book.stock_qty)` / 负库存数 | NOT_RUN | 同上 |
| 采购单样本 | NOT_RUN | 同上；且 `seed.ts` 不含采购种子 |
| 到货单/到货行样本 | NOT_RUN | 同上 |
| 同一 ISBN 跨供应商重复条数 | NOT_RUN | 同上 |
| 活库表结构与 schema.prisma 一致性 | NOT_RUN | 同上；且无 migrations，可能漂移 |

## 脱敏

- 人员真名 → `<人员名>`；手机/座机 → `<手机号>`/`<电话>`；地址 → `<地址>`
- 金额（`price`/`unitPrice`/`totalAmount`/`lineAmount`）、`bankAccount` → `<金额>`/`<银行账号>`
- 供应商名称 → `<供应商A>`/`<供应商B>`；`.env` 口令不记录、不复制

## 待 Owner

- B1（无 git：快照 vs `git init`）、B2（D1–D4 方向）、B4（可达数据库地址）—— 阻塞 G0 出口
- 试点维持 UNSET（B3 未拍）
