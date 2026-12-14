# 鱼鱼运行时事实卡

## 底座

- 实际安装版本：`ds-bot 0.5.1`，装在 `C:\Users\Administrator\.dsh-yuyu\profiles\web\node_modules\ds-bot`
- 安装来源：`file:C:/Users/Administrator/AppData/Local/Temp/ds-bot-0.5.1.tgz`，不是 npm 可升级包，也没有 `.git` 源码
- 公开最新：npm 与 GitHub 主分支均为 `0.3.10`，比本地 0.5.1 旧
- 结论：`npm install ds-bot@latest` 是降级，会覆盖二开件；在拿到 0.5.1 之后的源码或新 tag 前，不升级
- 冻结备份：`D:\guli\backups\ds-bot-0.5.1-20261125\ds-bot-0.5.1.tgz`
- SHA-256：`9ec21fcf06561506984bdbc30aeb901db35f5b16720c0457e5acb199dfdcd916`

## 鱼鱼实例

- home：`C:\Users\Administrator\.dsh-yuyu`
- 主 Bot：`鱼鱼`（`session-2b6fe74d-2bf8-43af-807d-78f98a11e58d`）
- 当前配置：role `主脑`、workDir `D:\guli\projects\guli-factory`、Instructions 1823 字（与 `docs/agents/main-brief.md` 同源）
- 改前备份：`C:\Users\Administrator\.dsh-yuyu\bot\state.json.bak-20261125-233343-fishbrief`
- 当前状态：实例未运行；`inflight.json` 留有 21:46 的旧回复队列，启动时注意先看是否自动续跑

## MCP

- `8797` 是 DS Bot / DSH 的入站 MCP 服务，供外部客户端操作 DSH 的 Bot、群、消息；不是工厂 `taskctl` 的工具服务
- 主 DSH 的 `mcp.json` 只存客户端 hash，端口 `8797`、`on: true`；无 `GULI_MCP_TOKEN` 时请求返回 401
- 鱼鱼 home 没有 `mcp.json`，也没有已挂的 MCP capability
- 给鱼鱼挂 `8797` 只能让它反过来操作 DSH Bot，不能让鱼鱼跑 `taskctl verify / evidence`；要接工厂，应该新建“工厂 taskctl MCP server”，或直接让鱼鱼用 shell 跑 `python scripts\taskctl.py`

## 当生产用时的边界

- 鱼鱼已有运行时：每轮 prompt 注入、长会话、记忆、handoff、group goal、Bot 间消息
- 工厂仍保留四件：外部证据账本、机器核验、复审与 Owner 签收、业务事实库
- 鱼鱼子 Bot 目前 `workDir` 全为空；要用它们接工厂任务，必须逐个给工作目录和交付规格，不能只改主脑
