# Step 08 验收记录：交叉复核与 Owner 裁决

- 状态：`STEP08_ACCEPTED`
- 机器门：`check-step08-acceptance.mjs`，57/57，EXIT 0
- 生成时间：2026-11-27 06:28（Asia/Shanghai）
- 机器结果：`STEP-08-ACCEPTANCE.json`
- 计划：`PLAN-DSH-OPS-01.md` Step 08 已标 `[x]`

## 1. 结论

Step 07 的 26 条候选已完成双路只读交叉复核，两方均覆盖 26/26：

| 复核方 | 模型 | 条数 | 结论 |
|---|---:|---:|---|
| 验收位 | `deepseek-account/deepseek-flash` | 26 | accept 15 / reject 3 / needs-owner 8 |
| 架构位 | `minimax-api/MiniMax-M3.1-Flash` | 26 | accept 17 / reject 2 / needs-owner 7 |
| 合并 | — | 26 | accept 14 / reject 2 / needs-owner 10 |

- 22 条两方同判；4 条分歧：`DEMAND-001`、`ACCEPTANCE-001`、`BOUNDARY-004`、`BOUNDARY-007`。
- 分歧和 6 条两方均 `needs-owner` 的条目共 10 条，归并为 7 个 `decisionKey`。
- Owner 全部选 A；最终 26 条全部落地：**accept 23 / reject 3**。
- `reject` 3 条：`ACCEPTANCE-003`、`ACCEPTANCE-009` 为重复项；`BOUNDARY-004` 按 Owner 决定并入 `DEMAND-003`，不单列。
- 23 条 `accept` 均保留 PRD 原文锚点和建议验收；没有“模型说通过所以通过”。

## 2. Owner 裁决

7 个 `decisionKey` 全部 `choice=A`，`decidedBy=Owner`，`decidedAt=2026-11-27T06:24:20+08:00`：

| decisionKey | 裁决摘要 |
|---|---|
| `D-RETAIL-OUTBOUND-SCOPE` | 本期不新增零售出库入口；§8.1 零售侧只做夹具隔离验收 |
| `D-D2-PURCHASE-FIELDS` | 本期新增 `order_type`、`batch_no` 字段并走 migration；未就绪即阻断 |
| `D-D3-MARC-RELEASE` | 本期只做适配器骨架和样例验收，不承诺试点可下发 |
| `D-CANCEL-RETURN-SCOPE` | 支持取消未出库订单；退货不入本期 |
| `D-BATCH-SPLIT-SCOPE` | 不支持一单多批次/分批到货；一行一批次 |
| `D-VARIANCE-CLOSE-SETTLE` | 有差异不自动关单；结算员人工放行 |
| `D-B4-CONCURRENCY-FINDING` | `BOUNDARY-004` 并入 `DEMAND-003`，并发断言保留在验收用例 |

## 3. 机器检查覆盖

57 项检查全部通过，主要包括：

- 复核文件存在、26 条、`finding_id` 无重复、两方覆盖完全一致。
- 每条复核均含 `verdict / reason / evidence_anchor / fact_conflict / executable`，verdict 值合法。
- 合并 26 条，复核前计数 14/2/10；22 条同判、4 条分歧与预期一致。
- 14 条复核前 `accept` 均有原文锚点和建议验收；10 条 `needs-owner` 均有 `decisionKey`。
- 7 个 decisionKey 覆盖 10 条未决项，全部为 A，均有 `decidedBy / decidedAt / evidence`。
- 最终 26 条全部为 accept/reject，计数 23/3；无 `owner_status=pending`。
- PRD 被审正文哈希仍为 `D362D419…F0452`；Review Log 只追加一次，表格 26 行，最终计数正确。
- `DECISION_LOG.md` 已含 `DEC-047`；计划 Step 08 `[x]`、Progress `[x]`，Step 07 未回退。
- 群账本中验收位 5,746 字、架构位 6,072 字清洁版均与项目内文件逐字一致。

## 4. 证据

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `PRD-PILOT-01.md`（追加日志后） | 18,577 | `3B8E45AFF22F1ED5A5D50AAEA7A2985A07C172EB957019EDC5E3EA96E71C969C` |
| `PRD-PILOT-01.md` 被审正文（前 10,191 字节） | 10,191 | `D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452` |
| `STEP08-REVIEW-VERIFY.md` | 8,429 | `F07916718173C3225270EFA32D9D55E5DC1F0A56D0275A8866F5A68B11F9BE41` |
| `STEP08-REVIEW-ARCH.md`（清洁 JSONL） | 8,762 | `CC286DB5417513DDE228F985CAC386667365658845A6C377D40E8889EDE712E8` |
| `STEP08-REVIEW-ARCH-FULL.md`（完整原始回复） | 10,516 | `70F2CECEA5DB55774B07B0EBF6603CC4AFD4985AECFBB22369C519A2F14136C2` |
| `STEP08-MERGE.json` | 30,987 | `0FB0D92D6178433FC6A4C6E8FBEB9A84F08A568CFAB60D86BFFB4EB076059833` |
| `STEP08-MERGE.md` | 12,404 | `B3A766B87DC836419C18B50082219618F8C6EEE46C687B6EE5510D855745FD37` |
| `STEP08-OWNER-DECISIONS.json` | 5,099 | `8C7555794D19A6FCE163791F257C33826551EF7A4C8B944744909C3691D0252C` |
| `STEP08-OWNER-DECISIONS.md` | 4,631 | `77FAC76032EB82BA3434CA132EAA1C96ED72035F635DA2FEA1B801CCE633B515` |
| `STEP08-RESOLVED.json` | 37,628 | `6F255B62CC6B51A1C33301043EA1F13E494A7B297C5091817A96F1A4D4704834` |
| `STEP-08-ACCEPTANCE.json` | 1,283 | `701C34E87B644217FB9B82E7B8820D420316CA1C60A164D1DCE74BCCF3395269` |

## 5. 边界与已知限制

1. 模型复核是意见，不是验收证据。每条 `accept` 以 PRD 原文锚点和可观察验收为准；`STEP08-MERGE.json` 保留两方原文。
2. `谷粒·验收` 原始 Bot 指令要求输出 PASS/REJECT，本次按复核 prompt 输出 26 行 JSONL；这是行为偏差，但 26 条 verdict 完整，且未把整段回复当 PASS。
3. `谷粒·架构` 先后发了两版：7,143 字完整版（26 条 + 合同/BASELINE 摘要）和 6,072 字清洁 JSONL；两版 26 条 verdict 完全一致，合并采用清洁版，完整版另存备查。
4. PRD 正文未改：前 10,191 字节哈希仍为 `D362D419…F0452`；只在末尾追加 `## 10. Review Log`。追加前有两行分隔空行，因此 Review Log 起始偏移为 10,193。
5. D1、D4 仍是开放项；D2、D3 本次只定“字段方案/骨架范围”，字段迁移与真实书目源尚未实现。Step 08 不把“已裁决”当成“已实现”。
6. 本步只做复核、合流和 Owner 裁决，不改业务代码，不写 `book-wholesale`。

## 6. 回滚

- 复核记录与合并表可删，不影响 Owner 决策。
- Owner 决策不删除；如后续变更，标 `superseded` 保留历史。
- PRD 的 Review Log 可整段回滚到前 10,191 字节；回滚后需重跑 Step 08 机器门。
