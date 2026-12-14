# Step 02 架构位只读评审

- 日期：2026-11-26
- 范围：`contracts/approval-center.schema.json`、`contracts/samples/approval-center.sample.json`、`scripts/validate-approval-center.mjs`、`PROJECT-ISOLATION.md`。
- 方式：只读评审；不改 `state.json`、不改 DSH Bot、不调用外部模型。
- 结论：**PASS（可进入 Step 03）**。契约结构完整，Meta-Kim 字段已落位；有 4 条残余风险，见第五节。

## 一、评审清单

| 维度 | 检查点 | 结论 |
|---|---|---|
| 项目隔离 | `projectId` 必填；`groupId` 必须等于项目群；群只做传输 | PASS |
| 待确认项 | `taskId`、`sourceBotId`、`answerEndpoint`、`status` 必填 | PASS |
| Meta-Kim 合同 | `standard/heavy` 必须有 `contractRef`、`planRef` | PASS |
| Meta-Kim 能力/查重 | `dedupeRef`、`capabilityRef` 必填 | PASS |
| 闸门状态 | `gateStatus` 与问题卡 `status` 解耦；`verified` 才要求 `reviewRef` | PASS |
| 独立复审 | `reviewRef` 指向复审证据；`reviewVerdict=PASS`；写审不同模型 | PASS |
| 证据 | `evidenceRefs` 必须指向存在证据；`review` 类型必须有 PASS/REJECT | PASS |
| 决策唯一性 | `decisionKey` 前缀=projectId；同 key 只能一条 active | PASS |
| 依赖 | `dependsOn` 不能自依赖；有环检测；未知依赖只警告 | PASS |
| 策略 | `light/standard/heavy` 三档齐全；flags 与 `requiredGates` 一致 | PASS |
| GPT 预审位 | `preReviewRef` 与 `reviewRef` 分离；不写 review PASS | PASS |

## 二、评审中修正的 3 个问题

1. **`reviewRef` 语义混淆**：原条件把 `status=answered/closed` 当作“任务已完成”，导致“问题已回答但任务仍在跑”被误要求复审。已新增 `gateStatus`（`not_started/running/waiting_review/verified/stopped`），只有 `verified` 才要求 `reviewRef`。
2. **样例引用不存在的合同/计划**：原样例用 `LIBRETAIL` 的 `CONTRACT.md`、`PLAN-001.md`，实际不存在，`--strict-files` 会失败。已改为 `DEMO`/`GATE` 两个真实合同，并新增两份 sample plan；`--strict-files` 通过。
3. **`reviewRef` 指向不清**：明确为“复审证据 ID（`ev-*`）”；若指向证据，必须是 `type=review` 且 `reviewVerdict=PASS`；路径型复审文件先落 Evidence 再引用。

## 三、实测结果

正常样例：

- `node scripts/validate-approval-center.mjs` → exit 0；2 项目 / 2 待确认 / 1 决策 / 3 证据 / 3 策略；并行组 `demo-frontend:1`。
- `node scripts/validate-approval-center.mjs --strict-files` → exit 0；合同与样例计划文件都存在。

正反例：

| 用例 | 期望 | 实测 |
|---|---|---|
| 问题已回答但 `gateStatus=running` | 通过 | exit 0 |
| `gateStatus=verified` 且 `reviewRef=ev-gate-review`（PASS、写审不同模型） | 通过 | exit 0 |
| `gateStatus=verified` 但 `reviewRef=null` | 失败 | exit 1 |
| `evidenceRefs` 指向不存在证据 | 失败 | exit 1 |
| `dependsOn` 自依赖成环 | 失败 | exit 1 |
| 同一 decisionKey 两条 active | 失败 | exit 1 |

## 四、架构判断

- 数据契约以“待确认卡”为入口，但把任务闸门放在 `gateStatus`，不再用问题卡状态代替任务状态；这是必要的解耦。
- `Project` 管合同与权重策略，`PendingItem` 管问题/审批/决策与任务闸门，`Decision` 管最终口径，`Evidence` 管可核验材料；四层职责没有互相污染。
- `GatePolicy` 把“轻活不套全闸门”变成数据，不再靠 Owner 记忆；`standard/heavy` 缺合同/规划直接拒绝。
- `preReviewRef` 和 `reviewRef` 分离，GPT 只能进预审，不会混进 Meta-Review 的 PASS 签字。

## 五、残余风险（不阻塞 Step 03）

1. `parallelGroup` 目前只校验数据类型；真正的并行聚合与冲突裁决在 Step 03/Step 08。
2. `answerEndpoint` 只校验非空；回跳链路是否真的能回到原 Bot/群，要 Step 03 实测。
3. `sourceBotId` 只校验非空；是否对应活 Bot，要 Step 03 接 `state.json` 后再校验。
4. 当前校验器是手写规则，不是完整 JSON Schema 引擎；后续若引入 Ajv，需要补一轮 schema 与手写规则的一致性测试。
5. 本次是主 Agent 按架构清单做只读评审，不等同“换模型独立复审”；正式生产前仍按 Meta-Kim 的写审换模型执行 `taskctl review`。

## 六、结论

Step 02 数据契约可交付：结构、样例、校验、隔离文档五件齐全；`--strict-files` 通过；反例均能拦住。Step 02 标完成，下一步进入 Step 03 的 P0 多项目原型。
