# 鱼鱼 Bot 0.5.1（ds-bot）拆解与可借鉴点

来源：`https://fan-geo.com:8443/dist/ds-bot-0.5.1.tgz`（10.5 MB，含 node_modules）。
它和上一个包不是一回事：`yuyu-market` 只是"市场页 + 安装按钮"（10.8 KB），这份 `ds-bot` 才是**多 Bot 团队本体**——Main Bot、Bot 之间互发消息、群聊、记忆、交接、审批、目标。

上游是 `Fei2411/DS-Bot`（Apache-2.0），本地是对 0.3.6 的派生（NOTICE 里逐条记了改动）。**我们只借设计，不 fork**（DEC-007）。

## 一、体量与分层

- 宿主半边 `src/host/` 63 个模块，约 1.2 MB 源码；页面 `client.js` 2.6 MB（打包产物）。
- 明显按"一个机制一个文件"切：`ledger`(7.7K) `handoffs`(23K) `approvals`(5K) `goals`(42K) `memory`(103K) `roster`(52K) `groups`(115K) `steer`(12K) `chat-index`(14K) `diagnostics`(11K) `schedules`(13K)。
- `cordis.patch.yml` 只挂两个 entry：`bot` 与 `web-search-auto`，并显式关掉宿主自带的设置壳（`ui-settings-general: disabled: true`）。

## 二、六个机制，按"对我们有用程度"排

### 1. 账本：每段对话一本 append-only JSONL（`ledger.js`）

`<home>/ledger/<book>.jsonl`，一行一条记录，只追加不改写。要点：

- 记录先落盘，再被读或投递。**"已投递/已答复"本身也是一条新记录**，不修改原行 → 天然可审计。
- 每条带 `seq`，内存里维护 `seq → record` 索引；读取按 `after(seq)` 增量取，不整本重扫。
- 每本书一条写队列，顺序落盘；`written(book)` 返回最后一次写的 Promise，**调用方可以拒绝在"没落盘"的情况下继续**。
- 崩溃写了半行：解析时丢掉不完整行，并在下一条前补一个 `\n`（`torn` 标记），不让新记录接在半行后面一起报废。
- 只读宿主（另一个进程在写）按文件大小判断是否需要重读。
- 内置 `importer`：账本上线前的老消息，第一次打开时从旧存储导入并一次性写成文件。

**对我们**：`taskctl` 现在是"DB 四表 + evidence 散文件"，状态与证据两处走。改成**每任务一本 `ledger.jsonl`**（`evidence/<task>/ledger.jsonl`），事件就是 `created/assigned/run/complete/review/verify/approve`，`seq` 递增，DB 只当索引。`complete` 落盘后用 `written()` 等真落盘再投递给复审——008 那次"复审只看到前两段"，本质就是投递副本先于落盘、且没有任何人校验过完整性。

### 2. 交接：一个"活"是一棵树，答复等子活回来（`handoffs.js`）

- A 让 B 干活 → 生成一个 work（带 id、发起方、接收方、父 work）。B 干活时又派给 C 的活挂在 B 的 work 下面。
- **答复只在所有子活都回来之后才上行**，并且把"回来了什么"一起带上；结果自己往上找路，所以没有 Bot 需要去催一个正在等它的 Bot——"催等待方"是唯一被拒绝的交接。
- 未完成的 works 写进 `state.json`，重启后继续等；回答迟到有 `LATE_ANSWER` 状态。

**对我们**：复审不该是"我发一条消息然后轮询文件"。应建成 work 对象（parent=任务 attempt），带 `children`、`deadline`、`late` 状态；`taskctl` 重启后从 `state.json` 恢复未决复审，而不是靠我记着去 poll。

### 3. 岗位是槽位，模型只是属性（`roster.js` + `family-slots.js`）

`FAMILY_BOT_SLOTS` 把"执行位/复审位"定义成固定槽位，Bot 装进槽位；**换模型不动槽位身份**。人设 `persona.js` 单独一段中文常量，注释写明"故意写成中文，保证 prompt 前缀逐字节稳定"，注入前用 `PERSONA_MARK` 判重（幂等，不重复堆）。

**对我们**：现在 `谷粒·执行01-MMX` 把模型焊进名字，换 MiniMax → DeepSeek 就得改名、改 `mcp.json`、重启。应改成 `谷粒·执行01`（槽位）+ `model: minimax/MiniMax-M3.1-Flash`（属性）；岗位人设单独 `docs/agents/roles/exec-01.md`，注入前查重。

### 4. 审批：pending 表 + 两家竞速 + stale 报错（`approvals.js`）

- 审批请求挂 `pending` Map，带 id、会话、Bot、工具名、理由（截 500 字）、详情。
- 私聊里 DSH 自己的审批卡和插件的答复**竞速**，谁先答谁赢，另一张自动撤销（`linked AbortController`）。
- 过期/已答再点 → 抛 `bot/stale`，"这个审批已经不开了"，而不是静默成功。
- Bot 退出群 → 自动 `cancelApprovals`。

**对我们**：`OWNER_APPROVED` 目前是"只有 qingchun 能写"的字符串约束。可升级为审批对象：`pending_approvals` 表 + 唯一 id + 有效期 + `stale` 错误码；过期自动失效并落一条 ledger，而不是永久悬挂。

### 5. 目标：分阶段验收 + 空转提醒（`goals.js`）

room 上挂一个 goal：`title / brief / rules(≤20) / stages(≤20，每段 acceptance ≤1000 字) / tasks(≤12) / notes / events(≤50)`；admin 用 `group_goal` 工具推进，用户从端点 steer；**没人推进且目标未完成时，relay 会唤醒 admin**（`GOAL_IDLE_NUDGES`）。归档进 `room.pastGoals`。

**对我们**：`plan.json` 现在只有 `budget`（max_tasks/rounds/concurrency），**没有阶段验收**。应加 `stages[]`：每段一句验收标准 + 是否通过；再加"空闲 N 分钟无人推进 → 自动出一条提醒"，这条正是我们最容易卡的地方（008 卡了两天没人动）。

### 6. 诊断：错误自动进日志，出报告前擦敏（`diagnostics.js`）

警告写 `<home>/logs/diagnostics.jsonl`（保留 200 条，单文件 1 MB 上限，堆栈截 8 行，正文截 2000 字）。**在保存前和展示前各擦一次**：`sk-*`、Bearer token、URL 里的 key/token 参数、home 路径。报告附 20 条，直接带去 issues 新建页。

**对我们**：`doctor` 的输出要能直接贴给外部，所以必须先擦 key 与本地路径；且应落 `logs/diagnostics.jsonl` 而不是只 print。

## 三、另外三个小而准的点

- **中文检索不靠分词**（`chat-index.js`）：SQLite FTS5 + trigram tokenizer，三个字以上直接用引号短语命中，短的退 LIKE，BM25 排序；索引是派生物，删了重建即可。我们 `evidence` 全文检索照这个来，别上分词器。
- **记忆是 Markdown + journal，不靠 git**（`memory.js`）：`MEMORY.md` 作入口、`## Index` 用 `[[topic]]` 链到分主题文件，每条 `[key: value]` 元数据；改动写 `journal.jsonl` 记"改前/改后"；**每个 Session 第一次渲染时冻结 memory 段**，保证 prompt 前缀稳定、命中缓存。
- **中途干预要立刻到**（`steer.js`）：正在跑的模型调用直接 cancel，把新消息插到下一轮队首；前台 shell 调用在干预时转成后台 job，让当前步先结束。

## 四、不建议抄的

- `groups.js` 115 KB 的群聊编排、`groups` 的 @ 转播轮次、IM 七平台适配（telegram/discord/slack/weixin/wecom/qq/dingtalk/feishu）——我们群试点只有一个群，MCP 已够用。
- `link.js` 手机端 Noise 加密链路、`office.js` LibreOffice 工具链、`browser/` Playwright 套件——与工厂交付无关。
- `client.js` 2.6 MB 的单文件前端。我们 `board` 一屏文本足够。

## 五、建议动手顺序

1. `ledger.jsonl` + `written()` 校验（治截断与证据散落，P0）。
2. 岗位槽位化 + persona 文件（治换模型改名，P0）。
3. `plan.json` 加 `stages[]` + 空闲提醒（治任务卡住无人推，P1）。
4. 审批对象化（P1）。5. `doctor` 擦敏落盘（P1）。6. FTS5 检索（P2）。
