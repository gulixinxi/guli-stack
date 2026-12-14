# 谷粒 Bot / DSH 状态快照

> 用途：任何新会话接手谷粒 Bot / 软件工厂的活，先读本文件，再动手。规则细节看同目录 `OPERATIONS.md`。
> 最后核对：2026-12-01 01:40（owner=qingchun）｜核对方式：读 `~/.dsh/bot/state.json` 与 `taskctl doctor`，五项全绿。

## 1. 三层结构（别混）

| 层 | 是什么 | 位置 |
| --- | --- | --- |
| 外壳 | 豆包客户端（对话 / MainAgent） | 当前桌面应用 |
| 工作台 | DSH = DeepSeek Harness，独立桌面应用（不是豆包插件） | `D:\Program Files\DeepSeek Harness\DeepSeek Harness.exe`，数据在 `~/.dsh` |
| 工厂 | 台账、协议、证据、执行器 | `D:\guli\projects\guli-factory` |

三者靠 MCP 连：`http://127.0.0.1:8797/mcp`。

## 2. 现有队伍（只有 2 Bot + 1 群）

| 位置 | Bot id | 模型 | 档位 | 角色 |
| --- | --- | --- | --- | --- |
| 粒长 | `session-ef28b2c7-3ba2-41ff-811c-af7d731cb354` | `openai-codex/gpt-6.2-sol` | high | 总协调主管：拆单、派活、巡检、核验、收口；不产出成品 |
| GPT | `session-dc40a8a2-f41f-4049-aa92-2c9b5d1d894a` | `openai-codex/gpt-6.1-terra` | medium | 复审 + 兜底救火；不接日常执行 |

- 群：`派活与回传` `session-d2d7e627-c99c-47f4-ab0a-3f4888669949`（admin=粒长，成员=粒长+GPT）
- 两个 Bot 权限均为 `danger-full-access`，workDir `D:\guli\projects\guli-factory`
- 不加 Bot、不新建群，除非 Owner 明确点头

## 3. 模型分工（一份 ChatGPT 额度，两个位置共用）

| 位置 | 默认 | 计费 |
| --- | --- | --- |
| 总协调（粒长） | `gpt-6.2-sol` / high | ChatGPT 订阅 |
| 复审（GPT） | `gpt-6.1-terra` / medium | ChatGPT 订阅 |
| 日常执行（脚本 `minimax-api`） | `MiniMax-M3.1-Flash` | MiniMax 订阅 |
| 视觉 / 口播 / 图文 | `MiniMax-M3` | MiniMax 订阅 |
| `deepseek-api` | 仅 Owner 点名 | **按 token 付费** |
| 新建 Bot / 新岗位 | 执行走 `miniMax-api`/`MiniMax-M3.1-Flash`，图文、视觉、口播走 `MiniMax-M3`；宿主默认模型不动 | 订阅 |

规则：复审与执行必须不同家族（执行 MiniMax → 复审 GPT）。

新增闸门（2026-12-01 补）：
- 新 Bot、新群、新岗位一律先经 Owner 点头，再改 `state.json` / `mcp.json` / `bots.json`；不得先建群、先喊“还差几个岗位”再补报批。
- 新 Bot 不改宿主默认模型。`DeepSeek` 是宿主出厂默认，不是工厂口径；`deepseek-api` 仍只在 Owner 点名时开，按 token 付费。
- 群里提岗位或模型，须同时给出 `bots.json` 里的槽位名和上表口径；台账里没有的岗位，先补槽位再建 Bot，不许先有 Bot 后补台账。

## 4. 脚本执行器（`taskctl run`）

`EXECUTOR_SCRIPTS` 现有四个：`mock`、`deepseek-api`、`minimax-api`、`codex`。

- `codex` = 本机 codex CLI（`codex exec -m gpt-6.2-sol -s read-only --ephemeral`），登录态 `~/.codex/auth.json`，走 ChatGPT 订阅，不烧 API 费
- 可用环境变量调档：`GULI_CODEX_MODEL`、`GULI_CODEX_EFFORT`、`GULI_CODEX_TIMEOUT`
- 订阅通道不回显模型名，回执里 `model_identity_unverified: true`

槽位表：`D:\guli\projects\guli-factory\docs\agents\bots.json`
（策划01/复审01/验收 = `codex/gpt-6.2-sol`；执行01/产品/供应链/零售/架构 = `minimax-api`；`bot_id` 均为 null，脚本执行器不需要 Bot）

## 5. 项目状态

`C:\Users\Administrator\.dsh\bot\guli-projects.json`

- `GULI-SITE`（谷粒官网）＝ `paused`
- `LIBRETAIL`（图书馆配）＝ `paused`

两个项目**未完工、以后要做**，只是停着：不建队、不建群、不起单；原 `roomId` 存在 `roomIdHistorical`。要重启项目：把 `status` 改回 `active`，再按“新群新队”重建（旧 roomId 与旧 botAllowlist 已失效）。

## 6. 常用命令

```powershell
cd D:\guli\projects\guli-factory
python scripts\taskctl.py doctor            # 五项自检（本机 shell 需 $env:GULI_MCP_TOKEN）
python scripts\taskctl.py list / board / idle / stats
python scripts\taskctl.py create --task-id ... --project LOCAL --type test --title ... --agent ... --executor codex --inputs <file> --criteria ... --check '{"type":"json_has_keys","file":"result_from_executor.json","keys":[...]}'
python scripts\taskctl.py assign --task <id> --agent <name> --executor codex
python scripts\taskctl.py run --task <id>
python scripts\taskctl.py complete --task <id>      # 轻活单直通 VERIFIED
```

MCP 客户端 token：`dsb_RRilUzXuI5suy6SpUt87_TckGpmK3Y-l4EDUfqB3uP0`
（存 `~/.dsh/bot/secrets.json` 名 `GULI_MCP_TOKEN`；Bot shell 里是 `DSH_SECRET_GULI_MCP_TOKEN`）

## 7. 改配置的正确姿势

1. 先 `taskkill /F /IM "DeepSeek Harness.exe"`，等 6 秒
2. 备份要改的文件（`state.json.bak-…` 这种命名）
3. 改 `state.json`（模型/权限/指令）或 `mcp.json`（Bot 与群授权）
4. 改模型时同步 `sessionModelSelections[<bot sessionId>]`
5. `Start-Process` 普通权限拉起，等 20 秒，回读验证 + 实发一条消息复测
6. 指令改动必须重启才生效

坑：普通权限 `taskkill` 杀不掉提权启动的 App；CU 在跨完整性级别点击会失败，用 CDP（`--remote-debugging-port=9222`）更稳。

## 8. 近期改动（按时间倒序）

- 2026-12-13：工作台（`scripts\workbench.py --serve 8802`）从只读改为本机写入口，现有七个键：新建项目 / 拆单 / 确认需求 / 派单 / 开跑 / 结单 / 验收 / 签收，全部转调 `taskctl`，面板不复制状态机；`4384` 试点快照页已停。口令在仓库根 `.workbench-token`，请求头 `X-Guli-Token`。同日新增 `taskctl draft`（拆单草稿，标准空只能存草稿）、`assign/run --note`（审计）、`approve` 出 `approval_bundle.json`（整包哈希）。验收命令见 `docs\dispatch\2026-12-13-面板全链路.md`。同日补 UI：VERIFIED 单的节点卡直接出「签收」按钮（原先只在「证据」tab 的操作列），底栏「待你确认 N 项」可点跳证据页；页头「＋ 新建项目 / ＋ 拆单」收进同一容器，栅格改四列不再换行。同日晚加 `taskctl signcheck`（只读）：逐单复算交付物指纹、复核 `approval_bundle.json` 哈希自洽、检测签后盘上漂移，按 A（LOCAL/BOT）/B（AUTOLOOP·CODE·MMX）/C（BRIDGE）分批；`--batch/--only/--json`。证据页加「本项目 / 全部项目待签」两个筛选。签收后不再 `location.reload`（原来会丢 `view` 回系统框架），改成 `GET /api/data` 拉新数据原地重绘；证据页加勾选框、全选与「签收所选」，逐单循环调 `/api/approve`。轻活单（`weight=light`）在卡片、证据行、底栏计数、批量全选四处一律不给签收入口，改显「轻活·免签」——`taskctl approve` 本来就不收轻活单。

## 清理（2026-12-13 20:0x）

- **删**：根目录 `_probe_last.txt`、`debug.log`（Chromium crashpad 噪声）、`dom4.html`（160KB DOM 快照）、`package-lock.json`（空锁）。
- **归档到 `_archive/`**（已进 `.gitignore`）：`db/factory.db.bak-008-a03`（修复前备份）、`meta-kim-stubs/{findings,progress,task_plan}.md`（工具脚手架空模板）、`probes/{probe_minimax,probe_minimax2,provision_minimax_bot}.py`、`probes/check_site_copy.py`（原 `.tmp_count_site.py`，站点文案词表检查）。
- **保留**：`graphify-out/`（11.6MB，AGENTS.md 声明的知识图谱，`graphify query` 依赖）、`evidence/`（28MB，签收证据）、`.meta-kim`/`.spec-workflow`/`.claude`/`.codex`（工具状态）。
- `logs/search.db`（85MB）是 FTS 派生索引，删了下次 `taskctl search` 自动重建（约 45 秒）；已在 `search --rebuild` 后自动 `optimize` + `VACUUM`，否则同样内容会多占 20%。

## 写口补齐（2026-12-13 22:0x）

面板十三个写口：`/api/project`、`/api/confirm`、`/api/draft`、`/api/task`、`/api/drop`、`/api/assign`、`/api/run`、`/api/complete`、`/api/verify`、`/api/approve`、`/api/review`、`/api/retry`、`/api/cancel`，另有 `/api/fail`、`/api/reqappr`、`/api/unit` 三个补位口，全部转调 `taskctl`：

- `/api/review` → `review --task <id> --local`：只对「COMPLETED + `review_required` + `review_verdict≠PASS`」开放，其余给 400 说明，防止白跑复审花钱；超时 900s。
- `/api/retry` → `retry --task <id>`：FAILED/BLOCKED（或复审 REJECT、核验失败过）的单开新 attempt，旧 attempt 证据保留。
- `/api/cancel` → `cancel --task <id> --note 工作台取消`：非终态单标 CANCELLED，不删证据。

节点卡动作按状态机出：派单（PENDING/FAILED/BLOCKED）、开跑（ASSIGNED/ACCEPTED）、结单（RUNNING）、复审（见上）、验收（COMPLETED）、签收（VERIFIED 且非轻活）、重派（FAILED/BLOCKED）、取消（非终态）。页头加「↻ 刷新」（走 `GET /api/data`，不刷整页）；底栏 `需求确认 / 验收签收 / 停滞待查` 三个数字都可点，停滞待查弹出浮层列出 RUNNING 无回执的单，点单号跳项目页再取消。

验证：`tests.test_workbench_write` 13 条通过；副本实例（`--db .scratch-*.db` + 8803）正测 `retry` 建出 `A03`、`cancel` 落 `CANCELLED`；对已签收单打三个新口全部被拦下未写库。**未测项**：`/api/review` 的正路（需一条 COMPLETED + `review_required` 的单且本机配有另一家族 API key，当前台账没有这类在途单）。

### 仍未开放的部分

- 面板不提供 `baseline`（快照）、`baseline-diff`、`deliverables`、`dispatch/handoff/work/context/resume`、`slot`、`team`、`contract`、`prd-verify`、`doctor`、`checks`、`export-ledger`、`search`，这些仍走命令行。理由是它们要么是只读核查，要么是配置/协作动作，不适合放在高频操作台。

### 第二轮补齐（2026-12-13 22:1x）

- `/api/fail` → `fail --task --kind content|provider --note`：只有 ASSIGNED/ACCEPTED/RUNNING 能标失败；FAILED 再标会被拒（先 `retry`）。节点卡出「挂起失败」，弹窗填 kind。
- `/api/reqappr` → `request-approval --task --ttl-hours --note`：COMPLETED/VERIFIED 才能开单，48h 有效；节点卡出「问 Owner」。已有 pending 单会被拒，先答那张。
- `/api/unit` → `unit --add/--rm/--bind`：需求层卡片出「＋ 单元」，单元卡出「挂单 / 删单元」；单元下还挂着单时删会被拒。
- 操作人：`taskctl` 新增 `actor_name()`，`orchestrator` 这一个笼统默认值会被环境变量 `GULI_ACTOR` 顶掉（`ledger_append` 与 `record_event` 同一口径）；面板调 taskctl 时注入 `GULI_ACTOR=qingchun@面板`，账本里能看出是面板点的，命令行仍记 `orchestrator`。
- 拆单草稿支持机器校验：`draft --check '<json>'`（可多次）存进 `task_drafts.checks`（旧库自动 `ALTER TABLE` 加列），promote 时原样带进 `create`；面板拆单弹窗加「机器校验」多行框，非合法 JSON 当场驳回。
- 验证：13 条面板测试通过；副本 8803 上 `fail` 正路把 `GULI-LOCAL-098` 推到 FAILED 且事件 actor 记 `qingchun@面板`；`request-approval` 开出 `APR-89E5939F`；`unit` 加/挂/删（有单时删被拒）；带 checks 的草稿落库并显示「机器校验 1 条」。真实台账未动：58 单（OWNER_APPROVED 44 / VERIFIED 2 / COMPLETED 3 待验收 / RUNNING 4 停滞 / FAILED 3 / CANCELLED 2），待审批 0。

### 第三轮补齐（2026-12-13 22:3x）

五个命令行动作搬上面板，全部转调 `taskctl`：

- `/api/seal` → `seal --task --src --dst [--prev --waive-rereview --waive-reason] [--register]`：单卡「定版」。按字节拷、哈希必须一致；勾「免二次复审」时上一稿与理由缺一不可，且只允许纯删字。
- `/api/attach` → `attach --task --files... [--attempt] [--note] [--append]`：单卡「补档」。retry 后把外部成品并进 attempt，「只追加」用于已 COMPLETED 的单。
- `/api/adopt` → `adopt ...`：需求层卡片「补单（导入旧任务）」。单号/项目/标题/原 attempt/证据目录必填，产出会拷进证据目录按字节入账；登记 OWNER_APPROVED 时 `--approved-by` 只认 Owner。
- `/api/squad` → `squad --plan [--project] [--verify]`：需求层卡片「召集」。真的会调执行器，超时放到 1800s，跑完在弹窗里回显输出。
- `/api/goal` → `goal create|list|start|report|done|rework|sync`：需求层卡片「目标」，弹窗顶部直接显示 `goal list` 的当前目标；report 必须带证据，reported 不等于 done。

验证：13 条单测通过；副本上 `seal` 两种模式（普通 / 免复审只删 8 字）、`attach --append`、`adopt`（导入 COMPLETED + 1 个成品）、`goal create` 与 `goal list` 均通过；`squad` 指到不存在的 plan 被 400 挡下（没做真实召集，避免误跑执行器）。真实台账未动：58 单，既有目标 `G-AUTOLOOP-01` 仍 reported。

### 第四轮补齐（2026-12-13 22:2x）：证据侧四个 + 自检

按“验收要看盘上真改了啥”的思路，把四个只读/留痕命令搬上面板，另加一键自检：

- `/api/baseline` → `baseline --task [--attempt] [--dirs...] [--force]`：单卡「快照」，跑之前拍仓库现状（清单 + sha256）进证据目录；同一 attempt 已有快照会被拒，勾「覆盖」才重拍；范围目录必须存在，否则 400。
- `/api/bdiff` → `baseline-diff --task`：快照弹窗里的「比对现状」，出新增 / 删除 / 改动与库结构变化清单，只读。
- `/api/deliver` → `deliverables --task --files... --reason`：单卡「交付物」（仅 COMPLETED/VERIFIED），从已登记产物里挑出真正的交付物，其余归过程件；理由必填并进账本。
- `/api/search` → `search --query --limit`：页头「检索」，全文搜证据与文档（FTS5 trigram，中文不分词）；关键词至少 2 字。
- `/api/doctor` → `doctor`：页头「自检」，检查库、执行器脚本、岗位槽位等，只读。

踩坑记录：`do_baseline` 第一版把 `ROOT / d` 当路径拼接（ROOT 是 str），请求直接断连、服务端无 traceback；改成 `os.path.join`。另外测试时 8803 端口有上一个脚本遗留的旧实例（`Start-Process` 的 PID 是启动器，不是真正的 python），请求打到了旧进程上，表现为“任务不存在”或空回包；此后脚本一律按端口收进程、每次换端口。

验证：`baseline` 首拍 268 文件、重复被拒、`--force` 覆盖、错目录 400；`bdiff` 出“新增 0 / 删除 0 / 改动 0”；`deliver` 在 `GULI-BRIDGE-004` 上留下 1 个交付物、2 个过程件；`search` 命中与“关键词太短”拦截正常；`doctor` 全绿。真实台账：59 单（多出的 `GULI-GASLI-013` 是 22:16 别处建的 R3-② 素材富媒体单，不是这两轮面板工作产生）。

### 界面打磨：系统框架执行层可读性（2026-12-13 22:5x）

执行层节点原来一行塞 `单号 + 标题前 10 字`，固定 172×54，标题被省略号吃掉，只剩编号可认。改法：节点放宽到 200×76，标题独占两行（新增 `.node.l2 b` 的 `-webkit-line-clamp:2`，只作用在系统框架视图，不动单元页与七段视图）；第二行改 `#尾号 · 状态 · 执行器`，单号尾三位保留追溯锚点。每列由 10 单降到 8 单，“另有 N 单”改成可点按钮，直接跳证据页看全量。验证：`py_compile` 过、页面内联 JS `node --check` 过、13 条单测 OK。

## 项目类型（2026-12-13 21:4x）

左栏按类型分三组：**业务在产**（`LOCAL`/`GULI-GASLI`/`GULI-BRIDGE`/`GULI-GEO`/`GL123`/`GULI-MEMBER`）、**待启动**（`DSH-OPS`/`LIBRETAL`，有 PRD 零单）、**测试与演示**（`DEMO`/`FACTORY`/`FACTORY-MCP`/`AUTOLOOP`/`CODE-LAB`/`GATE`/`GULI-PILOT`，17 单协议自检期产物）。测试组默认折叠，点组标题展开。映射在 `scripts\workbench.py` 的 `PROJECT_KIND`，**只影响展示**，台账 `project_id`、单号、证据不动；未登记的新项目默认算业务。同轮补窄窗媒体查询（≤820px 隐藏 KPI、按钮换行），原来 578px 宽时页头会竖排。

- 2026-12-01：粒长指令补三条闸门（新 Bot 不改宿主默认模型；提岗位/模型须带槽位名与订阅口径；口径不清先回 Owner）；备份 `state.json.bak-20261201-025004`，重启后回读校验通过
- 2026-12-01：新增 §9 协作边界（豆包只读台账、不代派岗位与模型）
- 2026-12-01：§3 补“新增闸门”（新 Bot/新群/新岗位须 Owner 先点头；新 Bot 不改宿主默认模型，DeepSeek 出厂默认不等于工厂口径；岗位提议须带 bots.json 槽位名）
- 2026-12-01：新增 `codex` 订阅执行器（`scripts\executor_codex.py`），`GULI-LOCAL-012` 实跑 122s 通过并 VERIFIED；槽位 策划01/复审01/验收 切 codex
- 2026-12-01：GPT Bot 降 `gpt-6.1-terra`/medium，角色改“复审 + 兜底”
- 2026-11-30：粒长改 `gpt-6.2-sol`；建 GPT Bot 与「派活与回传」群；群授权与 token 注入修复
- 2026-12-01：两项目改 `paused`；删 7 个自建岗位 Bot 与两个旧项目群

备份都在 `C:\Users\Administrator\.dsh\bot\` 下，文件名带时间戳，可回滚。

## 9. 协作边界（豆包 = 外壳对话 MainAgent）

- 工厂口径只有三个出处：`OPERATIONS.md`、本快照、`docs\agents\bots.json`。豆包不拿记忆或群聊只言片语当口径。
- 岗位、模型、建 Bot/建群、派活顺序属于粒长职权。豆包只回读台账、转述事实，**不出选项卡、不排班、不代派**；被问“建不建、用哪个模型”时，答案是把台账现状和差异摆出来，交回 Owner 或粒长。
- 豆包负责的活：写交付物（文档、报告、代码改动）、按台账回答“现在是什么状态”、把 Owner 的话原样转给粒长。
- 两边说法不一致时以台账为准；豆包指出差异，不替任何一方裁决。改动工厂配置要 Owner 明确点头，并按 §7 走（备份、改 state.json、重启、回读）。
