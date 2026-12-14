# Guli Workbench → 版本批准 → taskctl → 本地 MCP stub → 回执 → 独立验收

**签核：Codex，2026-12-11。结论：隔离候选通过；正式 Bot、云工作台和生产派单仍为 NO-GO。**

## 实现范围

- `workbench/server.py` 提供仅绑定 `127.0.0.1` 的同源 HTML 与 JSON API。可创建合成版本、模拟客户/业主批准、合成 code 工单、排队派单、查看当前状态及绑定回执、触发独立验收。历史验收明确标记是否仍属当前版本。所有身份明确标为 `SIMULATED_LOCAL_ROLE`。
- `factory/scripts/taskctl.py` 新增显式 `--approval-profile integrated` 和 `link-release`。integrated 模式的 code/test 工单未关联、版本/摘要不匹配、双批准不齐、输入哈希漂移时，`run`/`dispatch` 在执行前失败；`complete`/`verify` 也复查当前版本。已关联任务不能通过 legacy 模式的这些入口继续执行。旧的未关联 legacy 流程保持原行为。
- `factory/scripts/approval_gate.py` 复用试点版本权威库，同一隔离 SQLite 内用 `BEGIN IMMEDIATE` 与 `(task_id, version)` 唯一约束认领。派单前再次检查并持有 SQLite 写锁直到 MCP send 返回，防止大改在最后检查与发送之间成为当前版本。认领一经发生即视为不确定发送；失败/超时不自动重试。同版本新 attempt 也不能再次派单。
- 集成回执必须明确给出 `task_id`、`attempt_id`、`scope`、`version`、`release_digest`、`status=PASS` 和 `checks`，且发送者和时间匹配。工厂保存 `receipt_sha256`，工作台独立验收复核认领、回执哈希、当前版本、精确验收 JSON，并调用实际 taskctl `complete --relay`、`verify` 后才由不同身份的试点复核员验收。相同回执重放返回已有验收，旧版回执不能签新版本。
- `pilot/approval_pilot/pilot.py` 的试点 attempt 表在共享 SQLite 中命名为 `pilot_attempts`，避免与工厂 `attempts` 表冲突；相应两处试点测试 SQL 已更新。此为 scratch 候选的库结构变更，未做旧试点 DB 迁移。

## 验证记录

| 命令（工作目录） | 结果 |
| --- | --- |
| `python -B -m unittest -q test_integration`（`workbench`） | 6/6；实际 HTTP API → taskctl 子进程 → localhost MCP stub；未批准零发送，批准发送一次，并行重复仅一次，错任务/错 attempt 拒绝，重试无二次发送，输入漂移拒绝，独立复核与回执重放，大改旧回执失效，跨源请求 403，无关 scope 保持批准。 |
| `python -B -m unittest discover -s tests -q`（`factory`） | 70/70。 |
| `python -B -m unittest discover -s approval_pilot -q`（`pilot`） | 7/7。 |
| `python -B acceptance_walkthrough.py`（`pilot`） | 27/27，合成数据；使用唯一 `demo-6af2732d.sqlite`。 |
| `node --test test/guli-control-health.test.js test/guli-control-ui.test.js`（`package`） | 6/6。 |
| `node plugin_smoke.mjs`（`workbench`） | 实际隔离插件 `/api/guli-control/health` 路由返回 200。 |

集成测试每次在 scratch 下建立唯一临时目录和显式 `integration.sqlite`，测试完成自动清理。MCP endpoint 只允许显式 `http://127.0.0.1:<port>/mcp`；测试未启动真实 Bot、未访问云端或外部 API。先前按包脚本执行 Node 测试时发现本隔离副本缺少 `test/harness-resolve.mjs`，改用原生 `node --test` 后 6/6。此 scratch 目录不是 Git 仓库，`git diff` 不可用。

## 本地手动查看

在 `workbench` 目录开两个终端：先运行 `python -B stub.py`，记下输出的 localhost MCP 地址；再运行 `python -B server.py --runtime-root <scratch目录内全新目录> --stub-endpoint <刚才的MCP地址>`。浏览器打开第二个终端打印的地址，按 release、task、confirm、approve、dispatch、accept 操作。`task_id` 使用 `GULI-SYNTH-001` 等合成编号。运行数据只写入指定 runtime root。

## 边界与下一步

这是未发布的本地 UI，审批身份与 Bot 回复均由本地 stub 模拟，不能作为真实授权、真实 DSH Bot 执行或云端接入验收。跨源限制防浏览器误调用，不提供用户认证。已认领但结果不确定的发送需人工核对，不自动补发。现有云端个人项目看板未改动；现有 DSH + Guli Bot 未替换。

**最小下一步：**在独立测试环境接入真实身份校验和测试 Bot 通道，沿用这套 taskctl 门禁与回执关联，使用新的合成工单复验一次；通过前不启用正式派单。
