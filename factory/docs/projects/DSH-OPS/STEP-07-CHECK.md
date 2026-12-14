# Step 07 检查记录：PRD 审稿包与三遍分析

- 状态：`STEP07_ACCEPTED`
- 日期：2026-11-27
- 项目：`LIBRETAIL`（内部真实项目，非客户现场）
- 审稿对象：`PRD-LIBRETAIL-PILOT-01.md`，`DRAFT_FOR_GPT_REVIEW`
- 审稿包 `source_hash`：`b99e219035ca98c8da0f17b9f8cbc75ae495fb8cf4989b82a06fc75130ce2f01`
- 模型：`openai-codex/gpt-6.2-sol`，DSH `谷粒·GPT审稿`，`/side` 通道
- 机器门：`scripts/check-step07-acceptance.mjs` → `STEP07_ACCEPTED`，35/35，failed=[]
- 人工筛选：用户回复“1”，确认全部按预筛：15 组 keep、11 条 merge。
- 结论：审稿包、三遍真实调用、结构化结果、原始回复、人工可读表均已落盘；Step 07 标 `[x]`。

## 1. 交付物

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `PRD-PILOT-01.md` | 10,191 | `D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452` |
| `PRD-REVIEW-20261127.md` | 21,051 | `8E8B1AB9959EFA6B23EA3276A350FB66CB63E8CA279514793D5CB1B115D12B51` |
| `PRD-REVIEW-20261127.json` | 64,480 | `9DAEB384B0DA01F0CC763B0635263A7FE4FD856FB8D1747BBDA6CBF602B34B32` |
| `PRD-REVIEW-20261127.raw.md` | 20,347 | `BF957E5C7B1C4B4F807016F09C2BB60C16CA20CBA250EEB5F0024AC4E978CD10` |
| `packets/*-demand.md` | 10,180 | `43F3D43A8BBFC6426F3281A461A9E50CAD278FB1EFFBE18F61998F9CA16FE7E6` |
| `packets/*-boundary.md` | 10,184 | `4D14B38AA360D54A7AA2D017C53E9E62BB850FFF39B5CCE7FE65425BB1B0125B` |
| `packets/*-acceptance.md` | 10,188 | `EBA1B5AAEE57EE918BEEA3B7BDCE2AF28942EFD0B74E89745EDAD2D2713529C4` |
| `STEP-07-ACCEPTANCE.json` | 1,282 | `E29217963A2E5F0A70D1676BA6D413560993720B2B735D83250CED07ABF6BE07` |

## 2. 三遍真实调用

| 遍次 | 时间 | 条数 | major | minor | 输入 tokens | 输出 tokens | side entry |
|---|---|---:|---:|---:|---:|---:|---|
| 需求审讯 | 05:39:31 → 05:40:08 | 7 | 4 | 3 | 3,793 | 1,703 | `5d6f274c-48da-40fd-98ae-24a039cfc69c` |
| 边界与异常 | 05:42:13 → 05:43:02 | 10 | 7 | 3 | 8,545 | 2,327 | `8bebb31a-0bbe-451a-bc0a-ed74d563b805` |
| 验收标准 | 05:43:32 → 05:44:21 | 9 | 6 | 3 | 13,991 | 2,273 | `a3b43274-ecda-44d7-a63c-9ca81fd4fc54` |

- 总候选：26 条（blocker 0 / major 17 / minor 9）。
- 原文通过 `raw_answer_sha256` 与 side 记录逐条核对；不是本地脚本伪造。
- 真实用量从 `C:\Users\Administrator\.dsh\bot\usage.sqlite` 的 `calls(kind='side')` 读取；未混入 `gpt-usage.jsonl`。

## 3. 机器检查

`scripts/validate-step07-prereview.mjs`：`STEP07_REVIEW_VALID`，415 项检查，failed=[]。
`scripts/check-step07-acceptance.mjs`：35 项检查，failed=[]，状态 `STEP07_ACCEPTED`。

关键检查：
- 三份审稿包同 `source_hash`，无邮箱、手机号、身份证、API Key、数据库连接串、密码、合同金额。
- 每遍输出都有 `finding_id`、`severity`、`sourceSection`、`evidence`、`question`、`acceptance`。
- 每条能指回 PRD 小节；ID 全局唯一；总数 ≥ 10。
- 结果 MD 有 26 行人工可读表；每条有 `keep/merge/drop` 预筛标记。
- `PRD-REVIEW-20261127.json` 与 side 原文哈希一致；三遍输入 token 递增。

## 4. 用户已确认的限制

- 用户选择“接受并记录限制”：三遍 `/side` 复用同一侧会话，上下文未严格隔离；不新建 Bot 重跑。
- 影响：26 条只作为候选发现；Step 08 必须由 `谷粒·验收`（DeepSeek）和 `谷粒·架构`（MiniMax）交叉复核，不能直接把模型原文当证据。

## 5. 人工筛选（已确认）

用户回复“1”，确认全部按助手预筛。26 条归并为 15 组，主证据 `keep` 15 条，补充证据 `merge` 11 条；不驳回任何原文。

| 组 | 主证据 | 合并证据 | 核心问题 |
|---|---|---|---|
| G-01 | `DEMAND-001` | `ACCEPTANCE-001` | 零售池隔离验收依赖本期不做的零售订单；未证明目标池实际扣减。 |
| G-02 | `DEMAND-002` | `BOUNDARY-009` | 采购单 `order_type/batch_no` 未确认；采购批次占位如何关联到货批次。 |
| G-03 | `DEMAND-003` | `BOUNDARY-004` | 预占与出库各写负向流水，可能同数量扣两次；未定义可分配量。 |
| G-04 | `DEMAND-004` | `BOUNDARY-010`、`ACCEPTANCE-004` | MARC 样例验收与试点下发未分开；来源未确认。 |
| G-05 | `DEMAND-005` | `BOUNDARY-002` | 取消/退货动作没有角色权限；`returned` 可选与状态机冲突。 |
| G-06 | `DEMAND-006` | `ACCEPTANCE-008` | `price_snapshot` 来源、形成时点、缺失处理未定义。 |
| G-07 | `DEMAND-007` | `ACCEPTANCE-003` | “每跳都有 `ref_type + ref_id`”是统一引用还是外键证明未定。 |
| G-08 | `BOUNDARY-001` | — | 分批到货/分批分配无推进条件；一行只能一个 `batch_id`。 |
| G-09 | `BOUNDARY-003` | — | 出库未校验订单组织、图书、分配批次与目标池一致。 |
| G-10 | `BOUNDARY-005` | `ACCEPTANCE-005` | 跨组织查询按什么关联判定归属；`LibraryBatch/StockMovement` 无 `org_id`。 |
| G-11 | `BOUNDARY-006` | `ACCEPTANCE-006` | 幂等键作用域、同键异内容、中断后恢复未定义。 |
| G-12 | `BOUNDARY-007` | — | 有应收差异时能否关单/结算未定义。 |
| G-13 | `BOUNDARY-008` | `ACCEPTANCE-009` | “回滚 migration”与“只回滚代码/配置”冲突；部分回填如何对账。 |
| G-14 | `ACCEPTANCE-002` | — | 用通用 4xx 判断拒绝，未区分业务校验，也未断言无库存副作用。 |
| G-15 | `ACCEPTANCE-007` | — | 分配失败、未分配即出库没有独立验收用例。 |

## 6. 后续

- 人工筛选已于 2026-11-27 确认：`HUMAN_CONFIRMED`，15 组 keep + 11 条 merge。
- Step 06–09 链路下一步是 Step 08：`谷粒·验收`（DeepSeek）与 `谷粒·架构`（MiniMax）交叉复核，Owner 对 D1–D4 和 `needs-owner` 裁决。
- Step 08 之前不得把这些候选发现写入 PRD Review Log，也不得把模型原文当验收证据。

## 7. 回滚

删除 `docs/projects/LIBRETAIL/PRD-REVIEW-20261127*`、`packets/` 与 `STEP-07-ACCEPTANCE.json` 即可；源 PRD `PRD-PILOT-01.md` 不受影响。不要删除源 PRD 或 side 原始记录；额度记录保留。
