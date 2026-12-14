# 谷粒软件工厂·运行规则（v0.1）

面向 Owner（qingchun）与工厂自身。回答三个问题：活怎么进来、谁干、下次还用不用这支队。

## 零、谁在调度（小队制）

### 三层结构，别混

| 层 | 是什么 | 在哪 |
|---|---|---|
| 外壳 | 豆包客户端（对话与 MainAgent 所在） | `D:\Program Files\Doubao\app\Doubao.exe`（2.37.16） |
| 工作台 | **DSH = DeepSeek Harness，独立安装的桌面应用，不是豆包插件** | `D:\Program Files\DeepSeek Harness\DeepSeek Harness.exe`（0.2.2-rc.5）；数据在 `~/.dsh` |
| 工厂 | 台账、协议、证据、执行器 | `D:\guli\projects\guli-factory` |

DSH 提供"人和模型"（Bot、模型通道、插件），工厂负责"单和证据"，两边靠 MCP（127.0.0.1:8797）连。**三者是三个独立程序，不是嵌套关系**：豆包是聊天窗口，DSH 是另一个有界面的应用，工厂是仓库。

### 小队制：一个长期项目一支队

仿小鱼的做法：**新开一个长期项目，就新拉一支小队**，把一个"脑子好"的模型放在队长位，由它拆活、指派、催办。

| 位置 | 人数 | 干什么 | 模型选型 | 能不能改状态 |
|---|---|---|---|---|
| 队长 | 1 | 拆单、指派、催办、汇总、向上报 | 推理强、上下文长的模型（当前：`deepseek-flash`、effort high） | **不能** |
| 执行 | 1–2 | 按工单干活、交产物 | 快且契约稳（`deepseek-api` 直连优先） | 不能 |
| 审查 | 1 | 按合同逐条挑错，判 PASS/REJECT | **必须与执行不同模型**（当前：MiniMax） | 不能 |
| 协调 | 0–1 | 只在需要人看着时加：转达、贴进度，不产内容 | 任意 | 不能 |

**队长管顺序，不管状态。** 状态只有 `taskctl` 能改，台账是唯一真相。队长说"这单该派给谁、下一单等哪单"，工厂照办；队长要是也想改状态，就变成两个真相源——这正是我们不做的。

### 模型怎么指定：按位置定，不按名字定

| 位置 | 选型规则 | 当前可用 |
|---|---|---|
| 队长 | 推理强、上下文长 | `deepseek-account/deepseek-flash`（effort high） |
| 执行 | 快、契约稳、有文件工具 | `minimax-api/MiniMax-M3.1-Flash`（能改仓库，额度宽裕）；`deepseek-api` 直连兜底 |
| 审查 | **与执行不同 provider 或不同模型** | MiniMax 写 → DeepSeek 审；DeepSeek 写 → MiniMax 审 |
| 高难 / 要自跑测试 | 配额闸内使用 | `local-codex-cli`（Codex），每日 ≤6 次 |

队伍卡用命令生成与校验：

```bash
taskctl team --project GULI-SITE --init   # 按模板生成 docs/teams/GULI-SITE.md
taskctl team --project GULI-SITE          # 校验：位置齐、名称/模型不空、执行≠审查
```

校验会拦下"执行和审查填同一个模型"——这是写审分离最容易犯的错。

### 一次任务的调度链

```
Owner 提需求
  → 队长（= 当前对话里的工厂主控）读合同、拆单、定依赖、指派模型与 Bot
  → taskctl create / dispatch（工厂落状态）
  → 执行器干活，出产物与哈希
  → 审查（另一模型）判 PASS/REJECT，写 review.json
  → taskctl verify（机器核验，含复审）
  → Owner 验收（唯一能写 OWNER_APPROVED 的人）
```

### 三条禁令

- **不要双调度**：群里不设会改状态的"总管 Bot"，队长只在对话层给顺序。
- **不要在群里直接派活**：那样绕过工厂，不建单、不留证据，事后查不到。
- **队长不碰文件、不签字**：队长只出"派谁、派什么、等什么"，动文件是执行器的活，验收是 Owner 的活。

### 项目生命周期

1. **立项**：PRD 进厂（第 0 步）→ 合同确认 → **建队**（写一张队伍卡 `docs/teams/<项目>.md`）。
2. **跑单**：工单按依赖排序，一次只派一单、只 @ 一个 Bot。
3. **结项**：写沉淀（`docs/lessons/<项目>.md`），小队转"归档"状态。
4. **复用**：同项目新需求直接唤醒原队；不同项目按第三节判定新建还是复用模板。

小队常驻不超过 3 支，每支 3–4 个位置；第 4 支起必须归档一支。

## 一、活怎么进来（入口固定五步）

0. **PRD 收件口**：外部聊好的 PRD 先进厂校验，不合规当场退回。
   - 拿去聊之前先给模板：`docs/PRD_TEMPLATE.md`（8 节：目标/受众/交付清单/语言与地区/不做/验收/素材与联系方式/上线与维护）
   - 收件：`taskctl prd --project GULI-TAX --file prd.md`
   - 结果：结构缺哪节逐条列出来；齐了自动起草 `docs/projects/<项目>/CONTRACT.md`，Owner 确认后才建单
   - 外部客户给的现成需求文档同样走这条，不区分来源
1. **立项在外部完成**：在网页版把 PRD 谈到能落地（目标、范围、不做什么、数据结构、验收口径），导出成 Markdown。
2. **进场先查重**：拿关键词查历史台账与项目目录，先回答"这件事是不是已经做过"。做过就停，别开单（2026-11-25 会员到期提醒重复劳动即此教训）。
3. **拆成工单**：一张工单只交付一个可验收的东西；字段固定：
   - `project_id`（项目，如 GULI-MEMBER / GULI-TAX / GULI-AMZ / GULI-LOCAL）
   - 背景与目标、明确不做的事
   - 输入文件（PRD 片段、样例数据）
   - 验收标准：可机判的写成 `--check`，其余写成文字由 Owner 判
4. **派单执行**：见第二节。

## 二、谁干：按能力派活，不按订阅派活（2026-11-25 修正版）

原则五条：**先用订阅额度、再花现金**（MiniMax 额度用不完，DeepSeek 要单独充值）、**写的人能干活才算执行**（MiniMax 和豆包都能动仓库，不必绕 Codex）、**能直连就直连**（比 Bot 快一个量级且证据更硬）、**写审必须不同家族**、**没接进来的能力不算可用**。

| 活 | 派给谁 | 为什么 | 备注 |
|---|---|---|---|
| 默认主力（文档、设计稿、代码、JSON 契约、改仓库） | **MiniMax-M3.1-Flash**（能读写仓库、额度宽裕）；直连端接通后优先直连 | 订阅已付费，额度不用也是浪费；1M 上下文 | 现经 Bot 约 26 秒/单，直连待建 |
| 夜间跑批、批量整理、长文生成 | **MiniMax**（订阅额度优先），跑完留证据 | 夜里没人抢额度，现金成本为零 | 不给 DeepSeek 排批量活 |
| 主力之一：内容类与吞吐活（文案、结构化契约、批量） | `deepseek-api` 直连 | 2026-12-04 复核：5 单全过、平均 3.6 秒、复审 0 驳回，命中"连续 3 单全过且 <10 秒" | 与 MiniMax 并行当主力，不再是"只做兜底"；按 token 计费，批量前先估字数 |
| 结构化校验、二次复核 | **换家族**：MiniMax 写→DeepSeek 审；DeepSeek 写→MiniMax 审；豆包写→MiniMax 审 | 写审分离 | `verify` 第 9 项硬拦 |
| 高难度 / 高风险（迁移、支付、权限、定价、疑难 bug） | **Codex + 豆包双意见**，冲突时 MiniMax 交叉核验 | 三个不同家族对着看 | Codex 配额 ≤6 次/日 |
| 生图 | 豆包侧工具为主；**MiniMax `image-01` 配好后作备用线路**（Owner 下午配） | 主线路即时可用；备用防豆包限流 | 配好前不写"可用" |
| 生视频 | 豆包侧工具为主；MiniMax `MiniMax-H3`（768P/2K、4–15s）备选 | 同上 | 视频 API 未接 |
| 语音/音乐 | MiniMax `speech-2.8`；music 系已退役 | 订阅里现成 | 未接，用前先验 |
| 协议自测 | `mock` | 确定性 | 不产业务成果 |

**唯一不能破的一条**：谁写的谁不能审。MiniMax 当主力写手，那复审就落在 DeepSeek 或豆包身上；反过来 MiniMax 当复审，主写就得换人。其余都可以按额度与速度灵活调。

**必须纠正的一个误区**：MiniMax 不能同时当"主力开发"和"审查"。写的人与判的人同模型，等于自己批自己作业。现在的配对是：

- MiniMax 写 → DeepSeek 审；
- DeepSeek 写 → MiniMax 审；
- Codex 写 → MiniMax 或豆包审（绝不让 Codex 审自己）。

**Codex 配额闸**：一天最多 6 次高难调用（改代码 / 疑难修复 / 方案对撞各算一次），超了自动降级到直连并在台账 `note` 记一笔。配额是稀缺资源，不能拿来干批量活。

**2026-12-04 周复核结论（Owner 当次书面同意后生效）**：

- `deepseek-api` 由兜底升为主力之一（内容类 / 吞吐），依据见上表；MiniMax-M3.1-Flash 仍为文档、设计稿、代码、改仓库主力，两者并行而非替换。
- `dsh-agent`（Bot 通道）暂停接新单，先把已有停滞单走完 review→verify 再恢复；原因是 6 单里 3 单卡在 `COMPLETED` 等复审，属闸门堵而不是通道坏。
- Codex 与 GPT 同属 openai-codex 家族，**互审不算异家族**；Codex 的活复审必须落 MiniMax 或 DeepSeek，反之亦然。
- 以上只改执行器分工，闸门、账本、`verify` 硬拦一律不动。

### 已建成：MiniMax 直连执行器（2026-11-25 实测）

| 项 | 值 |
|---|---|
| 脚本 | `scripts/executor_minimax.py`（`--executor minimax-api`） |
| 端点 | `https://api.minimaxi.com/v1/chat/completions`（**不是** `api.minimax.io`，那边 `/v1/chat/completions` 报 invalid api key） |
| 模型 | `MiniMax-M3.1-Flash` |
| 实测 | 首单 2.55 秒（Bot 通道 26 秒），JSON 契约干净，算术正确 |
| 坑 | 该模型默认带 `reasoning_content`；传 `thinking:{"type":"disabled"}` 会 400，一律不发 |
| 密钥 | `refs.MINIMAX_API_KEY`（`GULI_MINIMAX_API_KEY` 可覆盖），只读不打印 |

硬规则：

- **写的人和审的人必须不同模型**（同一个模型自己审自己，等于没审）。
- **能直连就直连**：Bot 通道要开界面、要令牌、要群，只在需要协作时用。
- **"Bot 说它改好了"要先看 diff**：改完由工厂核哈希/跑测试，不采信口头。

## 三、团队：什么时候复用，什么时候新建

判定顺序，命中即停：

1. **同一项目、同一套数据/账号** → 复用原团队（只换 `project_id` 与工单）。
2. **不同项目但同一能力类型**（都属"内容生产"或都属"后端开发"）→ 复用同一团队模板，不新建群。
3. **需要不同外部身份/权限**（财税资质、亚马逊店铺账号、不同小程序 AppID）→ 新建团队与群，MCP 客户端单独授权。
4. **会同时改同一个仓库/同一份数据** → 拆开（两个群），避免群内串话与互相覆盖。

群数量克制：常驻不超过 3 个群。每个群 3–4 个 Bot：
- 需求/架构 1（把 PRD 拆成工单）
- 执行 1（主写）
- 审查 1（另一模型，挑错）
- 协调 1（只做汇总与转达，不产内容）

## 四、多主题并行怎么区分

- 用 `project_id` + `task_id` 前缀区分：`GULI-TAX-001`（税务）、`GULI-AMZ-001`（亚马逊选品）、`GULI-LOCAL-001`（同城推广）。
- 台账按 `project_id` 过滤，互不干扰；证据目录同样按任务隔离。
- 一个群可服务多个 `project_id`，但**一次只派一张工单**，派单消息只 @ 一个 Bot。

## 五、Meta-Kim 八闸门怎么落到工厂（2026-11-25 评估结论）

> DSH 多项目层的逐项承接见 `docs/projects/DSH-OPS/META-KIM-FUSION.md`；本表是工厂入口口径，那份是协作层与 GPT 预审位的映射，两份不冲突。

结论：**不做 ds-bot 插件，也不照 0.5.1 的模式**（0.5.1 是二开版，不进基线；且插件状态活在 DSH 进程里，
重启即丢、升级即废，还会让"闸门状态"和"台账状态"变成两个真相）。

做法：**状态机用 taskctl（硬），流程纪律用群提示词（软）**，台账是唯一真相。

| Meta-Kim 闸门 | 工厂里的对应物 | 硬/软 |
|---|---|---|
| Critical 目标合同 | 工单 `create`：目标、不做的事、验收标准；项目合同存 `docs/projects/<project>/CONTRACT.md` | 软（合同文件）+ 硬（缺字段建不出单） |
| Fetch 能力盘点 | `CURRENT_CAPABILITY_MATRIX` + 执行器可用清单；派单前确认该执行器有实测记录 | 软 |
| Thinking 方案与交付契约 | `--check` 与 `--criteria`：这就是交付契约，机器可判 | 硬 |
| Execution 执行 | `run`（直连）/ `dispatch`（Bot 群） | 硬 |
| Review 初审 | `complete`：退出码、产物哈希自检 | 硬 |
| Meta-Review 元复审 | `taskctl review`：由**另一个模型**（试点审查 MiniMax）判 PASS/REJECT，结论落 `review.json`，`verify` 强制校验 | 硬 |
| Verification 现实核验 | `verify`：7 项 + checks；缺证据不通过 | 硬 |
| Evolution 沉淀 | 决策日志 + 变更记录 + 本手册；失败 attempt 不清理 | 软 |
| Dealing 中途变更 | 禁止在原单叠加：`cancel` 旧单 + 新 `task_id` | 硬 |

两条补充纪律：

- **小单不套全闸门**：单文件改动、一条文案、一次查询，直接做；跨模块、涉及数据迁移/支付/权限，才走完整闸门。
- **写审必须换模型**：写的人与判的人不同模型，否则等于没审。

### 与闸门对应的命令

```bash
# 闸门1：先有合同，再建单
taskctl contract --project GULI-TAX          # 生成模板（必须填「目标」「不做」，否则建单被拒）
taskctl create --task-id GULI-TAX-001 --project GULI-TAX ... --review

# 闸门4-5：执行与初审
taskctl assign --task GULI-TAX-001 --agent <租户> --executor deepseek-api
taskctl run --task GULI-TAX-001
taskctl complete --task GULI-TAX-001

# 闸门6：独立复审（另一模型，默认群内 MiniMax）
taskctl review --task GULI-TAX-001 --reviewer 试点审查 --model MiniMax-M3.1-Flash

# 闸门7：核验（内部会检查 review.json 是否 PASS、是否写审同模型）
taskctl verify --task GULI-TAX-001
```

`--review` 省略时视为轻单，不强制复审；标准单和重单一律带 `--review`。

## 六、验收与成本

- 机器能判的必须机器判：`json_equals` / `json_has_keys` / `file_exists`；判不了的（文案好坏、方案可行性）由 Owner 判。
- 只有 Owner 能写 `OWNER_APPROVED`；Agent 不得自称已验收。
- 直连按 token 计费，长文任务先估字数；Bot 通道走账号额度，注意并发与限速。
- 失败证据不清理：失败过的 attempt 留着，是下次的参照。
- **`--check` 的 `file` 以 attempt 证据目录为根**，执行器产物在 `work/` 下，所以要写 `work/result_from_executor.json`，不是 `result_from_executor.json`（2026-11-25 首单栽在这，留一手教训）。

## 七、定期复核：每周调一次分工

分工不是定死的。每周五出一次复核表，用数据说话，不用印象说话。

```bash
taskctl stats --out docs/reviews/2026-W48.md    # 按执行器：单量/通过率/失败/平均耗时/复审驳回
```

判读规则（写死在 `taskctl stats` 输出里）：

| 信号 | 结论 |
|---|---|
| 某通道复审驳回率 > 30% | 不适合当主力，降为补充 |
| 失败 > 2 单且都是超时/空回执 | 换通道或先调预算 |
| 新通道连续 3 单全过、平均 < 10 秒 | 可以升主力 |
| 执行与审查出现同模型 | 立刻纠正，改队伍卡 |

复核产出只算**建议**：改分工要 Owner 一句确认，然后改本手册 + 记一条决策日志。谁都能提，只有 Owner 能定。

人工触发也行：`taskctl stats` 随时能跑，不看日历。

## 八、召集：一句话拆成一支小队（`taskctl squad`）

以前只能一单一单跑；现在一句话就能拆成多单，按依赖**分轮并行**。

```bash
taskctl squad --plan docs/demo/squad_demo.plan.json --verify
```

`plan.json`：

```json
{"project": "DEMO",
 "budget": {"max_tasks": 8, "max_rounds": 5, "max_concurrency": 3},
 "tasks": [
   {"task_id": "GULI-SQD-001", "type": "content", "title": "同城推广三渠道首图文案",
    "agent": "谷粒·执行01-MMX", "executor": "minimax-api",
    "inputs": ["docs/knowledge/LOCAL-PROMO.md"],
    "criteria": ["三渠道各一条", "不承诺客流"],
    "checks": [{"type": "json_has_keys", "file": "work/result_from_executor.json",
                "keys": ["douyin", "xiaohongshu", "wechat_group"]}],
    "depends_on": [], "review": false},
   {"task_id": "GULI-SQD-004", "type": "content", "title": "把三条文案合成九宫格",
    "depends_on": ["GULI-SQD-001"], "...": "..."}
 ]}
```

规则：

- **建单+派人顺序做**，任何一单建不出来就停，不做半截队伍。
- **执行按依赖分轮**：一轮里所有依赖已清的单**同时开跑**（最多 4 个进程）；被依赖的单必须 `VERIFIED` 或 `OWNER_APPROVED` 才算清账，否则下游 `run` 直接被拒（`deps_unmet`）。
- 
### 点对点派单（`--bot`）

群里派单容易"谁看到谁接"，点对点更清楚：

```bash
taskctl dispatch --task GULI-BOT-002 --bot 谷粒·执行01-MMX --wait 20 --polls 6 --fields '{...}'
taskctl complete --task GULI-BOT-002 --relay      # 把回执固化成 result_from_executor.json
taskctl review  --task GULI-BOT-002 --bot "谷粒·复审01-DS" --reviewer "谷粒·复审01-DS" --model deepseek-flash
taskctl verify  --task GULI-BOT-002
```

- `dispatch`/`review` 都支持 `--bot`（走 `send_to_bot` + `read_chat` 轮询），不给 `--bot` 就走群。
- `complete --relay` 必带，否则回执只躺在 `relay.json` 里，`verify` 找不到交付物。
- 复审 REJECT 会把任务落到 `FAILED`，`retry` 开 A02 重做，旧 attempt 保留。

`--verify` 顺手核验；需复审的单仍会被第 9 项拦，复审照样走 `taskctl review`。
- 跑完打一张汇总表；卡住的单单独列出来，不假装成功。

首次实测（2026-11-25）：三单并行一轮，2.5–7 秒全部 VERIFIED。

### 分组（DSH 的「新建分组」）怎么用

**用，但只分"人"，不分"账"。**

| 做法 | 说明 |
|---|---|
| 一项目一分组 | 分组名 = 项目编号（如 `GULI-TAX`），只放本项目的队长/执行/审查 |
| 公共池一分组 | 跨项目共用的 Bot 单独放"公共岗位"，不塞进任何项目组 |
| 分组不产生新真相 | 状态永远在 `taskctl`；分组只决定"谁一起出现、谁一起被召集" |
| 授权按组勾 | MCP 客户端按分组授权，一个组一个令牌，缩小爆炸半径 |

不做的：按"任务的日期"或"临时想法"建组（三天后就成一堆垃圾组），也不建一个"什么都装"的大组。

## 九、两套运行模式：平时我调度，直播召集预置队

### 模式 A：常规（默认，99% 的活）

Owner 在豆包里说一句 → 我（MainAgent）当总调度：查重 → 收 PRD → 合同 → 拆单 → 派给直连执行器或 Bot → 抓复审 → 机器核验 → 报你验收。

好处是**一个入口、一本账**。你不必记哪支队伍、哪个 Bot 在线。

### 模式 B：直播 / 演示（少数，为"看得见"）

在 DSH 里另开一个房间，由一位队长 Bot 现场召集队伍、派单、复审、验收，镜头跟着走。

**但不现场造人**：建 Bot 要开界面、选模型、勾 MCP 权限、调只读/可写，镜头前做这些既慢又容易翻车。做法是：

1. 队伍**提前建好**（`docs/teams/POOL.md` 三支预置队）；
2. 直播只演四步：**召集 → 派单 → 复审 → 验收**，每步都有真实产物和真实 JSON 回执；
3. 演示单落在 `DEMO` 系项目账上，**不混进生产项目**，事后 `export-ledger` 归档；
4. 全程状态仍由 `taskctl` 改；现场"队长"只说话不改状态——观众看得到调度，看不到两个真相源。

结论：**B 是 A 的表演壳，不是第二套系统。**临时拉队可以做，但要落 DEMO 账，且演完就散。

### 储备层缺什么（2026-11-25 盘点）

| 层 | 现状 | 缺口 | 谁补 |
|---|---|---|---|
| 知识库 | 骨架 + 谷粒业务口径已立（`docs/knowledge/`） | 微信小程序、亚马逊、税务、同城推广四份平台口径 | Owner 给事实，我整理 |
| Agent 提示词 | 四位置模板已立（`docs/agents/PROMPTS.md`） | 还没贴进 DSH Bot 的系统提示词 | 建 Bot 时一次贴完 |
| 队伍 | 三支预置队已写卡（`docs/teams/POOL.md`） | **缺一个可写的 MiniMax Bot**（现有 MiniMax 是只读审查） | 需在 DSH 里新建 |
| 交付模板 | PRD、合同、队伍卡已有 | 站点骨架、代码仓库骨架、周报骨架 | 第一批项目时顺手沉淀 |
| Skill | DSH 插件若干，但"作业指导书"没有 | 按业务写 5 份：小程序、亚马逊、税务、海报、短视频 | 与知识库同步写 |


### 预算（plan.json 的 `budget`）

- `max_tasks`：最多几单；超了在建单前就拒，不留半截队伍
- `max_rounds`：最多几轮并行；超了停下等人工，不自动续跑
- `max_concurrency`：单轮并行进程数，1–8，默认 4
- 默认值 12 单 / 6 轮 / 4 并发；L 级任务建议 8 单 / 5 轮 / 3 并发，逼自己拆小

## 十、账本与岗位槽位（2026-11-25 落地）

### 账本：每个 attempt 一本 `ledger.jsonl`

位置：`evidence/<task>/<attempt>/ledger.jsonl`，一行一条，**只追加不改写**；"已投递/已答复"也是新记录。

- 记录形如 `{"seq": 5, "ts": "...", "event": "deliverables", "actor": "executor", "data": {...}}`
- `seq` 从 1 连续；写一行就 `fsync`，没落盘不算数
- 半行（崩溃写了一半）读取时自动丢弃，下一次写入前补换行，不让新记录跟着报废
- 事件类型：`created` / `status` / `deliverables` / `review_dispatch` / `review_prompt` / `review_reply`

生效位置：

- `complete`：先给交付物算 `path/bytes/sha256` 入账，再改状态；账本不完整直接拒绝进入复审
- `review`：派发前两道门——账本完整 + 交付物与登记指纹一致；不过就不发
- 复审提示词里带**指纹表**（文件名/字节/sha256/本地路径），并要求复审先核对指纹、能读文件就读全文；摘要只作定位
- `verify`：账本必须完整，且账本登记的指纹与此刻磁盘一致；复审后文件被改会被判"复审后交付物被改动"

一条命令看历史：`python scripts\taskctl.py show --task GULI-LOCAL-009`（DB 事件）+ 直接读 `ledger.jsonl`（文件事实）。

### 岗位槽位：身份与模型分开

见 `docs/agents/NAMING.md` v1.1 与 `docs/agents/bots.json`。要点：

- 槽位（`执行01`）是身份，`model`/`executor`/`bot_id` 是属性；换模型只改属性
- `slot disable` 停用但保留 `bot_id`，不再"删了重建"（重建会换 id，`mcp.json` 全要改）
- `taskctl slot list` 与 `board` 都会显示槽位当前模型

### 岗位模板：把"起什么 Bot"变成可复用件

见 `docs/agents/roles.json` 与 `docs/agents/roles/*.md`。要点：

- 三个内容岗位模板：`口播手`、`图文手`、`复核员`；模板里只留四处占位：`{{PROJECT}}`、`{{FACT_SOURCE}}`、`{{FACTS}}`、`{{COORDINATOR}}`
- 槽位绑定模板：`slot bind --slot 口播01 --name 谷粒·口播01 --role video --instructions docs/agents/roles/口播手.md`
- 交付前用 `taskctl slot brief --slot 口播01` 打印完整指令，直接贴给 DSH 建 Bot；不再靠即兴写提示词
- 模板里写死「字数以 `taskctl verify` 机器结论为准」「写审不同家族」「只回正文不写文件」三条，避免每个项目重复叮嘱
- 新槽位默认 `--disabled`，绑到具体 `bot_id` 后再 `slot enable`，防止空槽位被误派单

### 阶段验收：`plan.json` 的 `stages`

```json
"stages": [
  {"name": "初稿", "acceptance": "有正文、无占位符", "tasks": ["GULI-LOCAL-011"]},
  {"name": "图卡", "acceptance": "16 张齐、字不糊", "tasks": ["GULI-LOCAL-012"]}
]
```

- 每个 stage 必须有 `name` + `acceptance`（一句可观察标准），引用的单必须在 `tasks` 里存在，否则 `squad` 直接拒跑
- `squad` 结束时打阶段表：`✅ 初稿（1/1）` / `⏳ 图卡（0/2）`，一段没全绿就别说这一段做完

### 卡点巡检：`taskctl idle`

```powershell
python scripts\taskctl.py idle --project LOCAL --minutes 120
python scripts\taskctl.py idle --all --minutes 30 --note-ledger
```

- 只报非终态（`VERIFIED` / `OWNER_APPROVED` / `CANCELLED` 不算停滞）
- 有停滞时退出码 2，方便挂定时任务：退出码非 0 就提醒
- `--note-ledger` 给每个停滞的单落一条 `idle_alert`，谁在什么时候发现的都留痕
- `board` 每行多一列「停滞」时长，底部对 ≥2 小时的单直接告警

### 自检：`taskctl doctor`

五项：数据库可读可写、执行器脚本齐全、岗位槽位（执行位/复审位都在且写审不同模型）、账本完整性、MCP 通道。

- 三档：✅ ok / ⚠️ warn（不阻塞，如本 shell 没注入 token）/ ❌ fail（拦住干活）
- 每次自检结果写 `logs/diagnostics.jsonl`（保留 200 条），**保存前和展示前各擦一次**：`sk-*`、Bearer、URL 里的 token/key、本地绝对路径、Bot 会话 id 后缀
- 输出可直接贴给外部看；有 ❌ 时退出码 1

### 全文检索：`taskctl search`

```powershell
python scripts\taskctl.py search --query "鸿源便利店" --limit 8
python scripts\taskctl.py search --rebuild --query "账本"
```

- 索引 `logs/search.db`（派生物，删了重建即可），覆盖 `evidence/` 与 `docs/` 里的 md/txt/json/jsonl/log/csv/py，单文件上限 8 MB
- SQLite FTS5 + `trigram` 分词：中文不用分词，三个字起就能命中；两个字的短词自动退 LIKE
- 增量：按 `mtime + size` 判变化，没改的文件不重扫；文件删了会从索引里清掉

### 审批单：`request-approval` / `approvals`

```powershell
python scripts\taskctl.py request-approval --task GULI-LOCAL-010 --ttl-hours 48 --note "对门外发"
python scripts\taskctl.py approvals --task GULI-LOCAL-010
python scripts\taskctl.py approve --task GULI-LOCAL-010 --by qingchun --request APR-1A2B3C4D
```

- 审批是对象，不是字符串：有 `id`、有 `expires_at`，过期当场标 `expired`
- 有待审批单时，`approve` 必须带 `--request`，对不上就拒；过期直接报 `stale`，不静默通过
- 没有待审批单时，Owner 仍可直接签（兼容旧流程），并在账本落 `approval_answered`
- 一次只允许一张 pending；要换条件先等它过期或先答掉

### 工单重量：`--weight`

```powershell
python scripts\taskctl.py create --task-id GULI-LOCAL-011 --project LOCAL --type content ^
  --title "查一条价格" --agent 执行01 --executor minimax-api --weight light ^
  --inputs docs\knowledge\LOCAL-PROMO.md --criteria "回答里注明出处"
```

- `light`：轻活，`complete` 当场直接 `VERIFIED`，不进复审、不进 Owner 审批；账本照记
- `standard`（默认）：全闸门，复审 + 审批一步不省
- `heavy`：与 standard 走同一套闸门，只是给自己做标记，方便周复盘按重量分档统计
- `light` 与 `--review` 互斥，会直接拒；轻活单想补复审，重建成 standard 单，不中途改重量
- `board` 多一列「权重」，周复盘能直接算本周轻活占比

### 交接有账：`handoff` / `handback`

```powershell
python scripts\taskctl.py handoff --task GULI-LOCAL-012 --to 复审01 --reason "等 PASS/REJECT" --prompt
python scripts\taskctl.py handback --task GULI-LOCAL-012 --result reject --note "第 1 次退回"
```

- 记的是「我把东西交给谁了、在等什么」：`handoffs` 表 + 账本 `handoff` / `handback` 两条事件，`handback` 带 `waited_minutes`
- 一单同时只许有一个未结等待；状态一推进，等待自动结掉，不会出现「已经 PASS 还挂着在等」
- `board` 多一列「等待」，直接显示「等 复审01 5m」；`idle` 另起一段报「在等人」，同样退出码 2，但**只报不催**
- `handoff --prompt` 打出带硬线的转交提示词：原样转交、不改写不摘要、字数金额自己复算
- 复审提示词也加了硬线：数字自己算，同类表述上次怎么判这次怎么判，要改判必须写明差异

### 失败要分类型：`fail --kind`

```powershell
python scripts\taskctl.py fail --task GULI-LOCAL-012 --kind provider --note "MALFORMED_RESPONSE"
```

- `content`：活没干对（编造、缺项），走 `retry` 退回重写
- `provider`：通道坏了（回执 JSON 截断、超时、401），先重试或换执行器，别当成稿子写错
- `attempts.failure_reason` 与账本 `failed` 事件都带 `kind`，周复盘能分开算

### 定版与免复审证据：`seal`

```powershell
python scripts\taskctl.py seal --task GULI-LOCAL-012 --src 审稿件.md --dst 成品.md
python scripts\taskctl.py seal --task GULI-LOCAL-012 --src 本稿.md --dst 成品.md ^
  --prev 上一稿.md --waive-rereview --waive-reason "复核员指定删「，不用绕」"
```

- 从审稿件**按字节**拷到成品，禁止人肉重抄；拷完再比 sha256，不一致直接拒
- 免二次复审只允许「纯删除」：`--prev` 做字符级 diff，出现任何新增字符就拒
- diff 统计（删几字、增几字、新增片段）和理由都入账 `sealed` 事件，事后能查为什么没再送审

### 字数与事实锚点交给机器：`checks`

```powershell
python scripts\taskctl.py checks --task GULI-LOCAL-011 --reason "复审三次算错字数" ^
  --add '{"type":"char_count","file":"out/口播.md","min":100,"max":150,"select":{"kind":"lines_prefix","prefix":"口播："}}' ^
  --add '{"type":"require_literal","file":"out/口播.md","values":["百盛小区南 80 米路西"]}'
```

- `char_count`：只数汉字 + 数字位（不含标点），`select.kind` 支持 `whole` / `lines_prefix` / `section_between` / `blocks_after_heading`
- `require_literal`：地址、电话、商品名必须逐字出现，等价于「一字不差」的机器判定
- `forbidden_pattern`：价格数字、活动词等禁区用正则卡住
- 增补只追加、不改原有验收标准，每条入账 `CHECKS_ADDED`，并写明理由
- 复审提示词会带上机器结论，并要求复审不得复算或推翻机器已判过的项：字数这类可机算的项不该交给会算错的模型

### 补档单的核验口径

`adopt` / `attach` 进来的单没有执行时刻的 pid、console.log，`verify` 自动切到 `imported` 口径：

- 不再要求 `observed_identity`、`result.json`、`console.log`
- 改查：`attached` 事件登记了每个成品、副本 sha256 与来源 sha256 一致、来源路径存在
- 复审仍然必过，`review.json` 里的指纹必须与磁盘一致
- 终端状态与真单相同：`VERIFIED` 之后由 Owner 签收 `OWNER_APPROVED`；账本里保留「事后补记」的原始说明

## 十一、从 ds-bot 借来的四件：上下文、工作树、记忆、阶段目标

这四件只做「工厂侧的最小实现」，团队运行时的真上下文仍由 ds-bot 管；工厂只保存可审计的那一层。

### 主脑指令：`docs/agents/main-brief.md`

- 主脑（DS Bot 主 Bot「大鱼」）的 Instructions 唯一来源；改这里，再同步到 Bot
- 只定调度纪律：何时发消息、派活三件事、建 Bot 查重、验收顺序、汇报三样、不可逆先问
- 当前已写入 DS Bot 主 Bot：role `主脑`、workDir `D:\guli\projects\guli-factory`、Instructions 1823 字（含第七节「开工与收工」，把 `context`/`work`/`goal`/`memory` 写进主脑动作）
- 改 `state.json` 前先备份，改完重启 DSH 才生效

### 上下文管家：`context` / `resume`

```powershell
python scripts\taskctl.py context --task GULI-LOCAL-011 --budget 12000
python scripts\taskctl.py resume  --task GULI-LOCAL-011
```

- 把任务身份、验收标准、checks、边界、阶段目标、本次产出、最近 12 条账本、未结等待与 work（含子结果）拼成「上下文包」，按字符算预算
- 到 80% 落 `context/<task>/<attempt>/checkpoint.json` 与 `checkpoint.md`
- `checkpoint.json` 的 `open_items` 同时记未结 handoff 和未结 work，`resume` 直接读最近一份
- 判定分两种：到停顿点（`COMPLETED`/终态/无未结等待与 work）就开新 part + 交接 note；仍在半途就就地 checkpoint，下一轮先 `resume`
- 不调用模型，不做「这轮记忆复核」；那是 ds-bot 的运行时能力，工厂不重复

### 工作树：`work open` / `close` / `list`

```powershell
python scripts\taskctl.py work open  --task GULI-LOCAL-011 --to 写手 --title "初稿" --parent WK-xxxx
python scripts\taskctl.py work close --work WK-xxxx --result pass --note "初稿过"
python scripts\taskctl.py work list  --task GULI-LOCAL-011
```

- 一块请求是一块 work，下面可以挂子 work；子结果按顺序追加到父 work 的 `child_result`，父不自动结
- 子 work 没结完，父 work 不能先结；同一 `owner_agent` 只允许一块未结 work（正在等结果的岗位不许再接新活，也不许把子活再派给自己）
- 最多 3 层；跨单协作走 `depends_on`，不要串 work
- 每次开关都写 `ledger.jsonl`（`work_open` / `work_close` / `work_child_returned`）

### 记忆分层：`memory add/show/journal/list`

```powershell
python scripts\taskctl.py memory add --layer team --text "地址统一写百盛小区南 80 米路西" --reason "事实源"
python scripts\taskctl.py memory add --layer project --project LOCAL --topic 价格口径 --text "价格只写「到店问价」"
python scripts\taskctl.py memory add --layer bot --agent 谷粒·口播01 --text "口播 30 秒按 4 字/秒控制"
python scripts\taskctl.py memory show --layer project --project LOCAL
python scripts\taskctl.py memory journal --limit 20
```

- 三层：`team`（全队共享）、`project`（项目共享）、`bot`（岗位私有），文件在 `docs/agents/memory/<layer>/...`
- `--topic` 会写同名子文件，并在 `MEMORY.md` 留 `[[topic]]` 链接
- 每次改动追加 `journal.jsonl`，记录改前/改后 sha256；不覆盖、不合并层
- 记忆只记稳定事实与口径；聊天记录、临时草稿不进记忆

### 阶段目标状态机：`goal`

```powershell
python scripts\taskctl.py goal create --project LOCAL --name "首版交付" --acceptance "三件成品齐全" --tasks GULI-LOCAL-011
python scripts\taskctl.py goal start  --goal G-LOCAL-01
python scripts\taskctl.py goal report --goal G-LOCAL-01 --evidence "evidence/GULI-LOCAL-011/A06/out"
python scripts\taskctl.py goal done   --goal G-LOCAL-01 --by qingchun --evidence "Owner 签收"
```

- 状态：`pending → working → reported → done`；`reported` 只是「交了」，不是「过了」
- `done` 三个硬条件：`--by qingchun`、有 `--evidence`、阶段内至少挂一个任务且全部 `VERIFIED`/`OWNER_APPROVED`；空阶段不能算 done
- `rework` 退回 `working`，必须写清哪里没过
- `goal sync --plan plan.json` 可以把 `plan.json` 的 `stages` 一次性登记成阶段目标

