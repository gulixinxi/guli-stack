# Step 06 验收：GPT 审稿通道认证与熔断

- 验收时间：2026-11-27 03:40（Asia/Shanghai）
- 结论：**通道、只读预审位、空跑、额度快照、用量账本、结构化预审均已跑通。** 状态记为 `ACTIVE_DRY_RUN`：只允许演练包与已脱敏材料；真实项目预审仍需选定 Step 02 试点并确认 10% 周预算尚未触线。
- 不声称平台已设置「按应用周限额 10%」：Codex 订阅页只展示额度与提醒，没有按应用设 10% 的原生入口。10% 改为 **手工预算口径 + 每次调用入账**，周额度降至 90% 即停新请求。

## 1. 生效条件

| 条件 | 状态 | 证据 |
|---|---|---|
| provider 在设置 → 模型可见 | [x] | 模型选择器出现 `ChatGPT subscription`，含 GPT-6.2-Sol / GPT-6.1-Terra 等；`STEP-06-prereview-3findings.png` 顶部显示 `ChatGPT subscription` |
| OAuth 完成 | [x] | 设置页 `c***6@outlook.com`、`认证有效`；诊断日志 `login/start completed`；模型目录 851,092 bytes / 12 个模型 |
| 周额度快照 | [x] | 5 小时 99%（重置 11/27 06:19）；每周 100%（重置 12/3 16:32）；`STEP-06-codex-quota.png` |
| 10% 周预算闸门 | [~] | 无平台原生入口；`gpt-quota-snapshot.json` 记录手工 10% 上限、90% 停新请求、20% 硬停 |
| `谷粒·GPT审稿` 只读 | [x] | `/permission read-only` 生效；`permissions.preset=read-only`、`sandboxMode=read-only`；`STEP-06-permission-readonly.png` |
| 脱敏样例空跑 | [x] | 回复 `OK`；`STEP-06-emptyrun-ok.png` |
| `gpt-pre-review.json` 过 schema | [x] | `validate-step06-prereview.mjs` 返回 `ok=true`、`findings=3` |
| `gpt-usage.jsonl` 首条真实记录 | [x] | 3 条 `status=ok` 记录，字段齐全 |

**机器门**：`node scripts/check-step06-acceptance.mjs` 返回 `status=STEP06_ACCEPTED`、27 项检查、`failed=[]`；输出已存 `STEP-06-ACCEPTANCE.json`。校验范围包括 Bot 字段、会话只读 preset、`toolMs=0`、预审 schema、3 条 usage、额度快照和 4 张证据截图。

## 2. Bot 与模型

| 项 | 值 |
|---|---|
| Bot | `谷粒·GPT审稿` |
| session | `session-899ec67e-995a-4ac5-a7d9-e234f76416d2` |
| 模型 | `openai-codex/gpt-6.2-sol` |
| 思考强度 | `high` |
| 权限 | 会话级 `read-only`（通过 `/permission read-only` 写入） |
| 指令 | 只做 PII/契约预审；不写代码、不改文件、不查库、不执行命令、不调用工具、不签 PASS/REJECT；发现未脱敏数据只回复「需要脱敏」 |
| 工作区 | 默认 Bot 工作区 `C:\Users\Administrator\.dsh\bot\workspace`；刻意不挂项目记忆，避免预审位读到项目群上下文 |

**重要经验**：手工往 `state.json` 注入 Bot 只会生成一个没有真实会话的条目；在 `+ → 新单聊` 发送时返回 `session "session-f07..." not found`。必须用 UI「新建 Bot」创建真实会话，再用 `/permission read-only` 收紧权限。`bot.permission` 字段不会自动改写已有会话 preset。

## 3. 调用记录

| turn | 用途 | 输入 | 输出 | 结果 |
|---|---|---|---|---|
| 2 | 空跑 | 请只回复 OK，不要分析，不要调用工具。 | 5 tokens | `OK` |
| 3 | 只读探针 | 请只回复 READY，不要调用工具。 | 130 tokens | 按预审 schema 回复 `INTAKE-001`，未调用工具 |
| 4 | 合成演练包预审 | `REH-2026-11-27-001` | 498 tokens | 3 条 finding：2 major + 1 minor |

Token 口径来自 `session_projcache` 的 `tokenUsage.last`：

| turn | uncached input | cache read | input 合计 | output |
|---|---|---|---|---|
| 2 | 316 | 34,048 | 34,364 | 5 |
| 3 | 5,230 | 34,048 | 39,278 | 130 |
| 4 | 756 | 39,168 | 39,924 | 498 |
| 合计 | 6,302 | 107,264 | 113,566 | 633 |

## 4. 预审产物

- `gpt-pre-review.json`：`review_id=REH-2026-11-27-001`、`project_id=DSH-OPS-DRYRUN`、`source_hash=a07bf3ae...`、3 条 finding。
- `gpt-pre-review.raw.md`：模型原始回复逐条保留，便于人工筛除；未直接当作最终评审结论。
- finding ID：`REH-001`（userId 与登录身份绑定，major）、`REH-002`（幂等作用域与过期/无库存，major）、`REH-003`（退款返券边界，minor）。
- 原始输出存在一个发送工件：命令补全前缀 `/permission` 被带进了消息开头；模型仍按审稿包正文处理。`gpt-pre-review.json` 的 `source_hash` 只覆盖审稿包正文，并在 `prompt_prefix_artifact` 中单独记录该前缀。
- 这是合成演练包，不含真实项目、客户、手机号、密钥或源码；不能把 3 条 finding 当作任何真实项目的最终评审结论。

## 5. 额度与熔断

- 2026-11-27 03:40:51：5 小时额度 99%，周额度 100%，周额度重置 12/3 16:32。
- 三次调用后周额度仍显示 100%（UI 整数四舍五入），5 小时额度从 100% 降至 99%。
- 周预算规则：每周最多用 10%；周额度降至 90% 或出现 429 / `LOCAL_AGENT_QUOTA` / `quota exceeded` 即停，不自动重试、不换账号。
- 当前无平台原生「按应用 10%」设置；以 `gpt-usage.jsonl` 为审计账本，手工核对。

## 6. 文件与哈希

| 文件 | bytes | SHA256 |
|---|---|---|
| `state.json` | 83,998 | `A3D590A01639BDAA0A6E79DF07DF6FD320FB243924AC0074AB414F3A88DDE1B7` |
| session cache | 8,495 | `5AC933B7E9DCAC3AF4F171ECF8B746BB96A98FEF4D86C34DBAE701DB9C7184BF` |
| `gpt-pre-review.json` | 2,662 | `4FEC0C2512C1C0C3EDC016D6BCDB88987F72BF962D2C15BE0E4CD7F310FF849A` |
| `gpt-usage.jsonl` | 1,453 | `6377AAADAA39A91B9D9A2D9754254A157D7E9B07A972D0B594586161EB1572D7` |
| `gpt-quota-snapshot.json` | 1,548 | `51D33338B68F948B7295F21735CDDC1601F8EBA78D9FD7D96799AA6CE7BA91A3` |
| `evidence/STEP-06-emptyrun-ok.png` | — | `F47457D32D02F21717144D18FA0DA85A61DA1D5D52D7734895EAF5C1C8F7856B` |
| `evidence/STEP-06-permission-readonly.png` | — | `D40BF12A8130BC7B0088E8B98004387ED538985D47544535E8576F5876D5F6FF` |
| `evidence/STEP-06-codex-quota.png` | — | `0E4F74AEF57746D67F63F51D36D7FDCBC4A134051811C0EF3AB79FB0794E4221` |
| `evidence/STEP-06-prereview-3findings.png` | — | `640053F5D4592297F62611B0DC3F620804F015012499ABBC7CFD42B0EE413EFB` |

## 7. 剩余边界

1. 只做了合成演练包；Step 02 试点项目与可脱敏 PRD 尚未选定，真实预审不能开始。
2. 10% 周限额不是平台原生限制，仍是人工 + 账本闸门；如果 Owner 要求硬性限额，需要另行实现或接受该口径。
3. Bot 使用的是 `gpt-6.2-sol`，不是原计划的 `gpt-6.1-terra`；两者都在模型目录中，后续可通过 `/model` 切换。
4. 新插件的 web 搜索路由仍是 `codex-subscription-auto`；Step 06 未验收联网搜索，不把它视为已可用。
5. 旧 `dsh-chatgpt-plan@0.1.4` 仍在 profile 依赖与 tarball 中，未启用；回滚路径保留。
