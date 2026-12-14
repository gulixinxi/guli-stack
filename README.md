# 谷粒三件套（guli-stack）

一个仓库装谷粒信息科技自用的三个部件，用来跑"人派活、机器干活、账本收口"的日常开发交付。

| 目录 | 是什么 | 入口 | 状态 |
|---|---|---|---|
| `factory/` | 谷粒软件工厂：任务台账 + 状态机 + 证据 + 复审判据 | `python scripts/taskctl.py`、`python scripts/workbench.py --serve 8802` | 在跑，60+ 单真实数据 |
| `bot/` | 谷粒 Bot：DSH 桌面端（Electron）源码，群、卡片、多模型、MCP、技能 | `npm run dev`（需 Node） | 在跑 |
| `panel/` | 谷粒面板 guli-control：项目登记、证据闸门、单卡写回、审计 | `panel/ops/guli-panel-server.cjs` | 在跑 |

## 口径（别搞混）

- 账只有一处：`factory/factory.db`，写入口只有 `taskctl`。
- 面板（8802）是只读展示 + 带口令的写代理，不是第二个真相源。
- 谷粒 Bot 负责执行与沟通，派活要落台账；卡片状态不等于任务完成。
- `factory/docs/` 里是决策与流程文档，`factory/evidence/` 是产物证据（含 sha256），都跟着代码走。

## 起服务

```powershell
# 软件工厂面板
cd factory
python scripts\workbench.py --serve 8802

# 台账
python scripts\taskctl.py board
python scripts\taskctl.py list --limit 20
```

```powershell
# 谷粒 Bot（源码）
cd bot
npm install
npm run dev
```

## 约定

- 不进仓库：`node_modules/`、`.venv/`、`logs/`、`graphify-out/`、`*.tgz`、`*.log`、`.workbench-token`。
- 大文件（>5MB）不进仓库，走证据目录或外部存储。
- 分支：`main`。改完先跑测试再提交：
  - `factory`：`python -B -m unittest tests.test_workbench_write`
  - `panel` / `bot`：`npm test`

## 来源

三个部件原本各自在 `D:\guli\projects\` 下独立开发，2026-12-14 合并为单仓库，历史以本仓库首次提交为起点；`gulixinxi/guli-factory` 旧仓库保留只读，后续开发统一在本仓库进行。