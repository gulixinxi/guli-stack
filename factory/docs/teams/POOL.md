# 常驻能力池（预置队卡）

> 与"一项目一队"不冲突：**池子是"人和模型"的库存，项目队卡是从池子里挑人写出来的**。
> 池卡不进台账、不签字、不改状态；项目立项后照 `docs/teams/_TEMPLATE.md` 写一张项目卡。
> 目标：任务来了**召集即用**，不在镜头前造人。

## 池子成员（DSH 侧现状）

| 名称 | DSH Bot | 模型 | 权限 | 能干什么 | 缺口 |
|---|---|---|---|---|---|
| 谷粒·架构 | `local-codex-cli` | Codex | 可写 | 高难代码、要跑测试的活 | 额度≤6 次/日 |
| 试点开发 | `local-codex-cli` | Codex | 可写 | 同上，备位 | 同上 |
| 谷粒·复审01-DS | `deepseek-account` | deepseek-flash | 可写 | 主力执行、复审 | — |
| 试点审查 | `minimax-api` | MiniMax-M3.1-Flash | **只读** | 复审 | 只读，不能当执行 |
| 试点协调 | `deepseek-account` | deepseek-flash | 只读 | 转达 | — |
| **谷粒·执行01-MMX** | `minimax-api` | MiniMax-M3.1-Flash | `workspace-write` | MiniMax 主力执行 + 群里协作 | 已生效：12:55 重启 DSH 后界面可见（数据层预置，备份 `state.json.bak-20261125-125128`） |
| 谷粒·执行01-MMX直连 | `minimax-api` 执行器 | MiniMax-M3.1-Flash | 本机进程 | 2.5 秒/单，不依赖界面 | 已通 |

## 三支预置队

### DEV-DEFAULT（写代码 / 做系统）

- 队长：谷粒·复审01-DS（`deepseek-account/deepseek-flash`，effort high）
- 执行：`minimax-api` 直连执行器（或 谷粒·执行01-MMX Bot）
- 审查：试点审查（`minimax-api/MiniMax-M3.1-Flash`，只读）
- 高难插队：谷粒·架构（Codex），≤6 次/日
- 必读知识：`docs/knowledge/GULI-BUSINESS.md`

### CONTENT-DEFAULT（文案 / 海报 / 短视频分镜）

- 队长：试点协调
- 执行：`minimax-api` 直连（长文、批量文案强）
- 审查：谷粒·复审01-DS
- 媒体：生图/生视频走豆包侧工具；MiniMax 图像配好后作备用
- 必读知识：`docs/knowledge/GULI-BUSINESS.md` + 对应平台口径（待建）

### REVIEW-POOL（只做审查，不产内容）

- 成员：试点审查（MiniMax）、谷粒·复审01-DS（DeepSeek）
- 规则：**谁写的谁不进这个池**；同一单只派一个审查者
- 输出：只回一行 JSON，`taskctl review` 直接消费

## 召集流程（直播/临时也走这个，别另开一套）

1. Owner 一句话立项 → 我从池里挑人，写项目队卡（`taskctl team --project <P> --init`）
2. PRD 进厂校验（`taskctl prd`）→ 合同确认 → `taskctl create --review`
3. 派单（`taskctl assign/run`）→ 复审（`taskctl review`）→ 核验（`taskctl verify`）→ Owner 验收
4. 结项：口径回写知识库，模板回写 `docs/demo/`，队卡留着复用
## DSH 分组（只管人，不管账）

当前已建分组：`公共岗位`，成员 `谷粒·执行01-MMX`、`谷粒·复审01-DS`。

| 分组名 | 放谁 | 用途 |
|---|---|---|
| `公共岗位` | 谷粒·执行01-MMX、谷粒·复审01-DS、试点审查、试点协调 | 跨项目复用，不绑项目 |
| `GULI-TAX` | 该项目执行 + 审查 + 队长 | 项目专属，MCP 单独授权 |
| `GULI-LOCAL` | 同上 | 同城推广项目 |

规则：分组名 = 项目编号；一项目一组；不按日期、不按临时想法建组；授权按组勾，一组一令牌。

### MCP 直发 MiniMax：已验证（2026-11-25）

- Bot：`谷粒·执行01-MMX`（`session-44ba8e11-2d36-456b-9813-466b856ecf04`），模型 `minimax-api/MiniMax-M3.1-Flash`
- 授权：`~/.dsh/bot/mcp.json` 客户端「谷粒工厂试点」的 `bots` 白名单
- 实测：`send_to_bot` → `read_chat`，2.4 秒回 `ACK GULI-MCP-LINK-002`
- 坑（务必记住）：Bot 必须在 DSH 界面「新建会话」见一次，才有会话实体；只改 `state.json` 克隆的 Bot 会报 `session/not-found`，数据层伪造无效
- 坑：在界面**重建** Bot 会换 id，必须同步 `mcp.json` 的 `bots` 并重启 DSH，否则 `send_to_bot` 报 "No Bot for this client"
