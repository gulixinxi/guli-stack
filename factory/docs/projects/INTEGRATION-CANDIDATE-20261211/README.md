# 隔离集成候选归档（2026-12-11）

## 来源
本批材料回写自隔离 scratch 目录 `D:\guli\factory-link-check-20261211-095154\`（非 Git 仓、仅 localhost 合成数据、未连生产/微信/QQ/真实 Bot）。原 scratch 为一次性集成与执行层选型环境。

## 总体结论
- **正式派单仍为 NO-GO**：审批身份是本地模拟身份，UI 未发布，未接真实身份校验与云端台账。
- 隔离候选路径已跑通：工作台 → 版本审批 → 现有 `taskctl` → localhost MCP stub → 回执 → 独立验收。

## 回写映射（scratch → 正本仓）
| 正本位置 | 来源 | 说明 |
| --- | --- | --- |
| `scripts/approval_gate.py` | scratch `factory/scripts/approval_gate.py` | 新增；integrated 审批挡板、唯一认领、回执校验 |
| `scripts/taskctl.py` | scratch `factory/scripts/taskctl.py` | 在正本基础上增量 +87 行：`--approval-profile integrated`、`link-release`、`integrated_claims/approval_links` 表；`EVIDENCE_ROOT` 支持 `GULI_EVIDENCE_ROOT` 环境变量覆盖（默认仍为仓根 `evidence/`）。回写前正本已备份至 `D:\guli\archive\backups\taskctl.py.bak-before-integrated-20261211` |
| `pilot/` | scratch `pilot/` | 审批试点权威库（`approval_pilot/pilot.py`、`test_pilot.py`、`acceptance_walkthrough.py`、`sample-review/` 合成样例） |
| `workbench/` | scratch `workbench/` | 隔离回环工作台适配：`server.py`、`stub.py`、`test_integration.py`、`plugin_smoke.mjs` |
| `portable_workbench/` | scratch `portable_workbench/` | 可换执行器工作台：`server_portable.py`、`pull_fixture.py`、两个测试、`TEST-RESULT.md` |

## 路径适配（回写时相对 scratch 布局做的调整）
- `scripts/approval_gate.py`：pilot 查找路径由 `parents[2]` 改为 `parents[1]`（正本仓根下直接挂 `pilot/`）。
- `workbench/server.py`：脚本路径由 `ROOT/factory/scripts` 改为 `ROOT/scripts`。
- 其余 `ROOT` 定位在正本布局下层级不变。

## 复测结果（回写后在正本仓本地跑过）
- `pilot/approval_pilot`：7/7 OK
- 工厂回归 `tests/`：70/70 OK
- `workbench/test_integration.py`：6/6 OK
- `portable_workbench`：9 tests OK（1 个真实 Codex echo 用例按设计 skip，需 `GULI_VERIFY_REAL_CODEX=1` 才跑）

## 关键结论与一手资料
- `验收结论.md`：NO-GO 阻断项与再验收条件。
- `执行层选型.md`：DSH / 谷粒 Bot / T3 / Orca / 鱼鱼取舍与一手链接。
- `TEST-INTEGRATION.md`：集成实现范围、验证命令、边界。
- `portable_workbench/TEST-RESULT.md`：可换执行器验收 + 跨端出站领取契约（2026-12-11）。
- `evidence/`：测试日志、验证脚本、合成回执与启动证据。

## 下一关（未完成，待 Owner 排期）
1. 在独立、私有、合成数据的云端联调环境接通真实身份与台账；仅为 Windows 测试执行器发放领取/回传权限，现有站点与入站端口不动。
2. 覆盖：未批零派、同版不重派、断线不盲重试、回到原工单、旧回执不可验收、受影响模块才暂停、开发与验收分离。
3. 候选代码仍属隔离性质，正式上线前不得把本地模拟身份当作真实鉴权，不得开放 Windows 入站端口或给执行器网站主账号权限。

## 未纳入本批回写
- `package/`：ds-bot 0.3.10-guli.18 隔离副本，归 ds-bot-port 仓单独管理，待核对同版本后再定。
- `provider-comparison/` 内 418MB 运行时/依赖/临时 sqlite，可重建，未回写。

## 清理执行记录（2026-12-11，Owner 批准后执行）
- 原 scratch 目录 `D:\guli\factory-link-check-20261211-095154\` 已整体清空并移除根目录；删除前根目录散落文档/日志/脚本/回执均已回写至本归档（根 8 文件 + `evidence/` 25 文件），无遗漏。
- 删除前旁路备份落盘于 `D:\guli\archive\factory-link-check-20261211\`：
  - `package/`（190 文件，guli.18 隔离副本，待与 ds-bot-port 主线核对归属）
  - `secrets-t3-home/`（4 个 .bin：ed25519 密钥对、mcp-oauth 签名盐、请求盐、服务端签名密钥）
  - `scratch-db/`（12 个 sqlite / wal / shm / journal，与原库逐一对应）
  - `synthetic-t3-synthetic-project/`（6 文件合成项目样本）
- 恢复方法：按需从上述备份目录按相对路径拷回；`package/` 须先在 ds-bot-port 仓判定权威源码后再决定是否合入，不得直接当可重建物覆盖。
- **待核实（未决）**：`package/` guli.18 与正本 ds-bot-port `work-0.3.10-guli.3-ui/` 有 152 个共同文件哈希不同、14 个 `src/guli/*` 定制层文件正本缺失，需在 ds-bot-port 主线判定哪份是 guli.18 权威源码。
- 注意：正本 `guli-factory` 仓当前工作区存在大量历史未提交改动（modified/untracked），与本次 scratch 清理无关，未在本批处置；`3a336b3`、`2e25270` 仅本地提交，仓尚未配远端，未推送。
