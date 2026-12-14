# 任务状态机（Guli Task Protocol v0.1）

## 正常路径

| 状态 | 进入条件 | 谁能改 | 落库字段 |
|---|---|---|---|
| `PENDING` | 任务创建、字段校验通过、输入哈希已算 | `taskctl create` | created_at |
| `ASSIGNED` | 已指定 agent + executor | `taskctl assign` | assigned_at, attempt 行创建 |
| `ACCEPTED` | 执行器/Agent 确认接单 | `taskctl accept` | — |
| `RUNNING` | 执行开始，进程已起 | `taskctl run` | started_at, console.log |
| `COMPLETED` | 退出码 0 且交付物哈希对齐 | `taskctl complete` | finished_at, output_hashes |
| `VERIFIED` | 自动核验 7 项全过 | `taskctl verify` | verified_at, test_evidence |
| `OWNER_APPROVED` | **只有人**（`--by qingchun`）能置 | `taskctl approve` | approval_status=approved |

## 异常

| 状态 | 含义 | 后续 |
|---|---|---|
| `FAILED` | 执行失败/核验不过/被 Owner 打回 | 可 `retry`（新 attempt） |
| `BLOCKED` | 被范围、权限、外部依赖挡住 | 可 `assign` 重排或 `cancel` |
| `CANCELLED` | 主动放弃 | 终态 |

## 允许的迁移（代码内硬校验）

```
PENDING        -> ASSIGNED | CANCELLED
ASSIGNED       -> ACCEPTED | BLOCKED | FAILED | CANCELLED
ACCEPTED       -> RUNNING  | BLOCKED | FAILED | CANCELLED
RUNNING        -> COMPLETED| FAILED  | BLOCKED | CANCELLED
COMPLETED      -> VERIFIED | FAILED
VERIFIED       -> OWNER_APPROVED | FAILED
FAILED         -> ASSIGNED          （仅 retry 路径，且必须新 attempt）
BLOCKED        -> ASSIGNED | CANCELLED
OWNER_APPROVED -> （终态）
CANCELLED      -> （终态）
```

任何不在表内的迁移直接报错，不静默放行。

## 核验 7 项（`taskctl verify` 实际执行）

1. 当前状态必须是 `COMPLETED`。
2. attempt 的 `exit_code` 必须为 0。
3. 交付物存在，且 SHA-256 与记录一致。
4. 输入文件哈希与创建时一致（被改动过就判失败，不允许"边跑边改输入"）。
5. `observed_identity` 必须含 `pid`、`machine_fp`、`collected_at`（自报身份不算）。
6. `acceptance_criteria` 非空，且证据目录内 `request.json`、`console.log`、`result.json` 齐全（`mcp-relay` 则要求 `request.json`、`reply.txt`、`result.json`）。
7. 回执 `source` 必须是 `executor-emitted` 或 `mcp-relay`；`manual-transcription` 直接判不通过。
8. `checks` 逐条执行（`json_equals` / `json_has_keys` / `file_exists`），任一条不满足即不通过。
9. 若任务是 `review_required=1`：`review.json` 必须存在、`verdict=PASS`、复审者不得等于执行者、
   复审模型不得等于执行模型（写审同模型一律不通过）。

## 建单前的两道前置校验（`taskctl create`）

- **项目合同**：`docs/projects/<project_id>/CONTRACT.md` 必须存在，且「目标」「不做」两节有实际内容
  （只有模板占位不算）。缺合同直接拒绝建单。`--no-contract` 只用于临时验证，事件里留痕。
- **交付契约**：`--criteria` 至少一条；`--check` 机器规则校验 JSON 结构。

## 闸门6 独立复审（`taskctl review`）

来源必须是与执行者不同模型的 Bot：默认 `试点审查`（MiniMax）。过程落 `mcp/review_prompt.txt`、
`mcp/review_send.json`、`mcp/review_wait_*.json`，结论落 `review.json`
（verdict / reasons / checked / reviewer / reviewer_model / sent_at / reply_at / token_fp）。
REJECT 不回退状态、只落事件 `REVIEW_REJECT`，`verify` 因此拦住；整改走 `retry` 新 attempt。

## 回执来源三分

| source | 含义 | 额外要求 |
|---|---|---|
| `executor-emitted` | 执行器进程自产 | 本地 `console.log` |
| `mcp-relay` | 工厂经 MCP 通道捕获执行器回复 | `transport`（endpoint、token_fp、evidence_dir、sent_at、reply_at）+ `mcp/prompt.txt`、`mcp/send.json`、`relay.json`、`reply.txt` |
| `manual-transcription` | 人工转录 | 不得用于自动 VERIFIED |

`mcp-relay` 的 `observed_identity` 由工厂中继进程采集，`observer=factory-relay`，只证明"谁中继的"，
不冒充执行器进程；模型身份仍由通道回传、未经签名，`model_identity_unverified` 保持 true。

## 不变式

- 一任务一 `task_id`，不可复用；重试必然新 `attempt_id`。
- 旧 attempt 的记录永不覆盖。
- 失败证据不清理。
- 验收权只在 Owner；任何 Agent 不得写 `OWNER_APPROVED`。
- 任务范围（`allowed_scope` / `forbidden_scope`）在信封里，执行器越界即 `BLOCKED`。
