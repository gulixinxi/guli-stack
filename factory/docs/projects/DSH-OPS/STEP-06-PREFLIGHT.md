# Step 06 预检：GPT 审稿通道认证与熔断

- 初检时间：2026-11-27 00:37（Asia/Shanghai）
- 初检结论：**旧插件阻塞在 provider 挂载**。`dsh-chatgpt-plan@0.1.4` 已安装、已写入 desktop profile，但当前 DSH `0.2.2-rc.5` 不在其兼容范围；设置 → 模型没有出现 ChatGPT plan，无法进入 OAuth、周限额和 Bot 创建。
- **变更（2026-11-27 00:52）**：Owner 改选「换兼容插件」。已安装并激活 `dsh-codex-subscription@3.2.31`；诊断日志显示 `loaded 3.2.31`，机器预检返回 `READY_FOR_AUTH`。最新口径见第 9 节；第 1–8 节保留为旧插件预检历史。
- 本记录只陈述预检事实，不把「未挂载」写成「认证失败」，也不在无 provider 时伪造任何 OAuth 或额度截图。
- **最终验收**见 `STEP-06-CHECK.md`；本文件第 1–9 节保留切换与认证前的历史，第 10 节补充登录、只读、空跑、额度快照的实际结果。

## 1. 版本与兼容性

| 项 | 实测值 |
|---|---|
| DSH Desktop | `@deepseek-ai/dsh-desktop` 0.2.2-rc.5 |
| ChatGPT plan 插件 | `dsh-chatgpt-plan` 0.1.4 |
| 插件兼容声明 | `engines.dsh = 0.2.1-rc.5 \|\| 0.2.2-alpha.2 \|\| 0.2.2-rc.1` |
| 是否覆盖当前 DSH | **否**。`0.2.2-rc.5` 不在声明列表。 |

`package.json` SHA256：`09E11DCF56AD5892BD50047E87454E2ECB660083816531B128889E953CEA4671`
插件目录：`C:\Users\Administrator\.dsh\profiles\desktop\node_modules\dsh-chatgpt-plan`
Profile：`C:\Users\Administrator\.dsh\profiles\desktop\package.json`，`dsh.profile.bundles` 已包含 `dsh-chatgpt-plan`。

## 2. UI 实测

设置 → 模型，模型服务商只有 3 个：

1. `DeepSeek deepseek-official`，2 个模型，已设置 key
2. `DeepSeek Account deepseek-account`，2 个模型
3. `MiniMax minimax-api`，2 个模型

没有「ChatGPT plan」账号卡，也没有 `codex-plan` 模型可选。截图：`evidence/STEP-06-models-no-chatgpt.png`，SHA256 `8EC527CE6A446050F82892F2E8950E428E8E9279E6F379CEDC95CBF4548F42B1`。

## 3. 凭据状态

`C:\Users\Administrator\.dsh\.credentials.yaml` 存在 `codex-plan/connection` 记录，但只有 hostId 等结构，不能据此认定已登录 ChatGPT。本文不记录任何 token、API Key 或其他凭据值。

判断（00:41 时点）：旧插件未形成 provider，凭据记录也不能替代 UI 连接状态；当时 OAuth 尚未进行、周限额尚未设置。**当前状态见第 10 节。**

## 4. 为什么不直接改兼容性

- 直接改 `engines.dsh` 或关闭兼容检查，属于违反当前计划约束的临时补丁，且可能让桌面端与 Bot 状态机出现未验证行为。
- 直接修改运行中的 `state.json` 或插件目录，可能破坏 profile，无法给出可回滚的验收。
- 因此本轮只做到预检，不绕过兼容性检查，不安装未批准替代插件，不向 ChatGPT 发送任何项目内容。

## 5. 可选路线（待 Owner 拍板）

| 方案 | 动作 | 风险 | 当前建议 |
|---|---|---|---|
| A. 换兼容插件 | 在插件页安装 `dsh-codex-subscription@3.2.31`（兼容 `>=0.2.2-rc.1 <0.2.3-0`，覆盖 rc.5） | provider 名称与设置页可能不同，需重新 OAuth；计划中的 `dsh-chatgpt-plan` 口径要变更 | 可评估，未获批准不安装 |
| B. 等上游更新 | 等 `dsh-chatgpt-plan` 发布支持 rc.5 的版本 | Step 06 停滞；不影响 Step 04/05 和 MiniMax/DeepSeek 链路 | 零风险，但无明确时间 |
| C. 降级 DSH | 把桌面端降到 `0.2.2-rc.1` | 影响现有 `ds-bot 0.5.8` 与已验收的 Step 04/05 环境；回滚成本高 | 不推荐 |
| D. 改插件兼容声明 | fork / 手改 `engines.dsh` | 关闭兼容性保护，后续升级不可复现 | 不做 |

## 6. Step 06 任务状态（旧插件口径）

| 任务 | 状态 | 说明 |
|---|---|---|
| 1. 认证 ChatGPT 订阅账号 | 阻塞 | 模型页无 provider，无法发起 OAuth |
| 2. 设置应用周限额 10% | 未开始 | 依赖任务 1 的 ChatGPT 应用卡 |
| 3. 创建 `谷粒·GPT审稿` 只读 Bot | 未开始 | 依赖 provider |
| 4. 写 `GPT-REVIEW-GUARD.md` | 已起草 | 规则文档可先行，见同目录文件 |
| 5. 创建 `gpt-usage.jsonl` | 未开始 | 等通道可用后写入首条记录，不建空账 |
| 6. 用脱敏样例空跑 | 未开始 | 不发真实项目内容 |
| 7. 生成 `gpt-pre-review.json` 并通过 schema 校验 | 未开始 | 依赖空跑结果 |

00:52 切换后：任务 1 从「阻塞」变为「可进入 OAuth」，其余仍按顺序等待。

## 7. 验收边界

- 机器预检（旧插件门）：`node scripts/check-step06-preflight.mjs` 返回 `status=BLOCKED_PROVIDER`、`EXIT=2`；其中 `dsh.version=0.2.2-rc.5`、`plugin.version=0.1.4`、`enginesDsh=0.2.1-rc.5 || 0.2.2-alpha.2 || 0.2.2-rc.1`，截图哈希与文档状态检查均通过。00:52 切换后已返回 `READY_FOR_AUTH`、`EXIT=0`，见第 9 节。
- 只有同时具备：provider 可见、OAuth 完成、**周额度快照 + 10% 手工预算闸门（平台无按应用设 10% 的原生入口）**、只读 Bot 已建、空跑成功、`gpt-pre-review.json` 过 schema，Step 06 才能标 `[x]`。当前结果见第 10 节与 `STEP-06-CHECK.md`。
- 当前证据只能证明「插件已安装但未挂载」，不能证明「账号不可用」或「额度不存在」。
- 未向 ChatGPT 发送任何 PRD、schema、客户信息或源码。

## 8. 下一步（已被 00:52 变更取代）

> 本节记录 00:41 的临时选择「等上游更新」；00:52 Owner 已改选「换兼容插件」，以第 9 节为准。

**Owner 决策（2026-11-27 00:41）：选 B「等上游更新」**。不改 DSH、不安装替代插件、不关闭兼容检查；Step 06 保持 `[>]` 阻塞，等 `dsh-chatgpt-plan` 发布支持 `0.2.2-rc.5` 的版本后，从本预检续跑。

1. 上游发布新版本后，先备份 profile，再升级插件；重新执行 `node scripts/check-step06-preflight.mjs`，返回 `READY_FOR_AUTH` 才继续。
2. 通道可见后，由 Owner 手动完成 ChatGPT 登录；助手只记录状态，不接触凭据值。
3. 再设置周限额、创建只读 Bot、空跑、生成预审包。

## 9. 方案变更：切换至 dsh-codex-subscription@3.2.31（2026-11-27 00:52）

Owner 改选「换兼容插件」，不再等上游。切换结果：

| 项 | 实测值 |
|---|---|
| 插件 | `dsh-codex-subscription@3.2.31` |
| 兼容声明 | `engines.dsh` 含 `>=0.2.2-rc.1 <0.2.3-0`，覆盖 DSH `0.2.2-rc.5` |
| Profile 依赖 | `"dsh-codex-subscription": "3.2.31"` |
| Active bundles | 含 `dsh-codex-subscription`；已移除 `dsh-chatgpt-plan` |
| Bundle patch | `cordis.patch.yml` 新增 `- id: codex-subscription`，配置 `webProvidersManagedByDsh: true`、`webSearchFallbackProvider: auto`、`webFetchFallbackProvider: http`；`web.searchProvider` 指向 `codex-subscription-auto` |
| 启动诊断 | `~/.dsh/state/codex-subscription/diagnostic-log.jsonl` 第 1 条：`loaded 3.2.31`，detail `DSH 0.2.2-rc.5, node v24.21.0, win32` |
| 机器预检 | `node scripts/check-step06-preflight.mjs` 返回 `READY_FOR_AUTH`、`EXIT=0` |
| OAuth | **已完成**：诊断日志 `login/start completed`；模型目录 851,092 bytes，含 12 个模型；设置页显示 `认证有效` |
| 周额度 / Bot / 空跑 / 预审包 | **已完成**：周额度快照 + 手工 10% 预算；`谷粒·GPT审稿` 只读；空跑 `OK`；演练包预审 3 条；详见 `STEP-06-CHECK.md` |

回滚备份：`docs/projects/DSH-OPS/backups/profile-before-step06-switch-20261127-0045/`

| 文件 | SHA256 |
|---|---|
| `package.json`（切换前） | `DC7ADBEAE235D72262221416B012E1403C4F1D3595120F0AAA5584D0F5815C9B` |
| `pnpm-lock.yaml`（切换前） | `E8C22913E84A35B2BFEA50F0BFA11F23E2205A8C05A1AFA716D6D0C69ACBDC39` |
| `cordis.patch.yml`（切换前） | `458FBF2F6960A14735AC1421422FB17AB97F0946C0C6FC35803958F30CCBADED` |
| `compatibility.json` | `3F8D0A1C60646D835536AF627BB0C7BC5F13D51CD5F74FBD8446E6BBB540876C` |

切换后哈希：

| 文件 | SHA256 |
|---|---|
| 新插件 `package.json` | `7EBD595744AE8593FE6EBBEABC79D52F20E2205C1A80E51AF637F697F0E41369` |
| Profile `package.json` | `E219513A70295E489F39E9E17B9122C765FC39510BFC3ABC1EDD87A9174EAA41` |
| Profile `cordis.patch.yml` | `A2112EC57881142535AC4156E4E177275F38443E8FD1AC8CDE9C8F6F9667427F` |
| 诊断日志（登录前 538 bytes 版本） | `B8572AF9D7B8669B1B58296929E8559C55F5A527B40CB34A19CF84D983BD1B6C` |

边界：

- 旧 `dsh-chatgpt-plan@0.1.4` 仍留在 profile 依赖中，但已从 active bundles 移除；tarball 仍在原路径，可回滚。
- `dsh-codex-subscription` 是社区插件，不是 DeepSeek 官方插件；本次只启用其 `openai-codex` 订阅 provider，不把插件自带生图、语音等能力纳入本项目验收。
- 新插件把 web 搜索/抓取路由改为 `codex-subscription-auto`；登录后仍只启用本次验收用到的 `openai-codex` 对话 provider，不把插件自带生图、语音、联网搜索纳入 Step 06 验收。
- 诊断日志已新增 `sequence:6 area:account message:"login/start completed"`；设置页显示账号 `c***6@outlook.com`、`认证有效`，模型目录已落盘。登录完成后不得把旧 538-byte 日志哈希当作当前日志哈希。

## 10. 认证后实测（2026-11-27 03:40）

| 项 | 实测结果 |
|---|---|
| 登录 | 设置 → Codex 订阅显示 `认证有效`；诊断日志 `login/start completed`；模型目录 851,092 bytes，12 个模型 |
| Bot 创建方式 | **改用 UI 新建**，不是只写 `state.json`。手工注入的 Bot 没有真实会话，发送时返回 `session "session-f07..." not found`；UI 新建的 Bot `session-899ec67e-995a-4ac5-a7d9-e234f76416d2` 有真实会话，可正常回复 |
| Bot 模型 | `openai-codex/gpt-6.2-sol`，`reasoningEffort: high`；界面选择时列表裁切，选的是可见的 GPT-6.2-Sol，不是计划中的 6.1-Terra |
| Bot 指令 | 只做 PII/契约预审；不写代码、不改文件、不查库、不执行命令、不调用工具、不签 PASS/REJECT；输入只接受脱敏审稿包 |
| 只读 | `/permission read-only` 生效；会话投影 `permissions.preset=read-only`、`sandboxMode=read-only`、`approval=ask`。**注意：`bot.permission` 字段本身不会给已有会话自动换 preset，必须用 `/permission` 写会话事件** |
| 空跑 | 提示「请只回复 OK，不要分析，不要调用工具。」→ 回复 `OK`；会话累计（turn1–2）`llmMs=9872`、`toolMs=0`、`ttftMs=9561`、`decodeMs=311`；turn 2 的 `uncachedInputTokens=316`、`outputTokens=5`、`cacheReadTokens=34048` |
| 只读探针 | turn 3 输入「请只回复 READY，不要调用工具。」→ 模型按预审 schema 回 `INTAKE-001 ... 未收到审稿包`；未调用工具 |
| 演练包预审 | `REH-2026-11-27-001` 合成积分兑换包 → 3 条 finding（2 major + 1 minor）；turn 4 `uncachedInputTokens=756`、`outputTokens=498`、`cacheReadTokens=39168` |
| 结构化 | `gpt-pre-review.json` 校验通过：`ok=true`，`findings=3`；`source_hash=a07bf3ae504ec7229dfbe21648229c5009f5d770f03d3127686e23f972f51cad` |
| 用量账本 | `gpt-usage.jsonl` 3 条真实记录，均为 `status=ok`、`stop_reason=complete` |
| 周额度 | 2026-11-27 03:40:51 快照：5 小时额度 99%（重置 06:19），每周额度 100%（重置 12/3 16:32），账号 `c***6@outlook.com`；额度去向面板显示“已用 79%（统计尚未完成）”，与顶部 100% 剩余不一致，按统计未完成记录，不作为已用周比例 |
| 周预算 | **平台没有按应用设 10% 的原生入口**；按 10% 周预算口径执行，每次调用写入账本，周额度降至 90% 即停新请求，20% 为硬停 |

证据：

| 文件 | SHA256 |
|---|---|
| `evidence/STEP-06-emptyrun-ok.png` | `F47457D32D02F21717144D18FA0DA85A61DA1D5D52D7734895EAF5C1C8F7856B` |
| `evidence/STEP-06-permission-readonly.png` | `D40BF12A8130BC7B0088E8B98004387ED538985D47544535E8576F5876D5F6FF` |
| `evidence/STEP-06-codex-quota.png` | `0E4F74AEF57746D67F63F51D36D7FDCBC4A134051811C0EF3AB79FB0794E4221` |
| `evidence/STEP-06-prereview-3findings.png` | `640053F5D4592297F62611B0DC3F620804F015012499ABBC7CFD42B0EE413EFB` |

结论：**Step 06 的通道、只读位、空跑、额度快照、用量账本与结构化预审均已跑通**。剩余边界是：只做了合成演练包，真实 Step 02 试点项目尚未选定；10% 周预算靠账本与人工闸门执行，不声称平台原生限额已设置。

