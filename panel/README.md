# 谷粒面板

DeepSeek Harness 的控制面板：读取 Bot 团队落盘的真实状态，把项目登记、证据闸门、单卡写回、审计与只读历史集中在一页。

## 能做什么

- **项目登记**：先登记群与项目，登记只进 `pending`，启用后才接任务；只有最终审批人能改。
- **证据闸门**：八个阶段逐段核对落盘证据，缺哪段直接标在卡片上。
- **单卡写回**：只对审批卡与问题卡开放写回，写前锁状态、备份 `state.json`、校验 revision，并写 9 字段审计记录。
- **审计与历史**：每次登记/启停/写回都追加到 `guli-registry-audit.jsonl`，可回查。
- **只读预览**：没有写权限时只展示，不提交、不写回。

## 路由

| 路由 | 方法 | 用途 |
| --- | --- | --- |
| `/api/guli-control/health` | GET | 只读健康契约，供运行时判断面板是否在位、版本是否匹配 |
| `/api/guli-control/snapshot` | GET | 台账快照 |
| `/api/guli-control/ui` | GET | 面板页面 |
| `/api/guli-control/actions` | POST | 单卡写回 |
| `/api/guli-control/registry` | POST | 项目登记与启停 |
| `/api/guli-control/answer` | POST | 问题卡回答（转 DSH 的 answer-question 通道） |

旧前缀 `/api/guli-bot/*` 保留一版别名，同一处理函数注册两次，一个版本后删除。

## 数据

- 状态：`%USERPROFILE%\.dsh\bot\state.json`
- 注册表：`%USERPROFILE%\.dsh\bot\registry.json`
- 审计：与注册表同目录的 `guli-registry-audit.jsonl`

路径与包名无关，改名不迁移数据。

## 安装

在 DSH profile 的 `package.json` 里把 `guli-control` 指向本包 tgz，并把 `dsh.profile.bundles` 里的旧 `guli-bot` 换成 `guli-control`，然后重启。

## 与 ds-bot 的关系

面板是只读适配层：不修改 ds-bot 的内部实现，只读它已经落盘的状态；写回仅限审批卡与问题卡。运行时包仍是 `ds-bot`，包 ID 与升级链不变。
