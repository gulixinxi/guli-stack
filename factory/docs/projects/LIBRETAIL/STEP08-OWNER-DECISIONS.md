# Step 08 Owner 裁决单

- 复核输入：`STEP08-REVIEW-VERIFY.md`（验收位，26 条）、`STEP08-REVIEW-ARCH.md`（架构位，26 条）
- 合并结果：`STEP08-MERGE.json` / `STEP08-MERGE.md`
- 结论分布：accept 14 / reject 2 / needs-owner 10
- 待 Owner 裁决：7 个 decisionKey，覆盖 10 条 finding
- **裁决状态：Owner 已于 2026-11-27 06:24 全部选 A；最终 accept 23 / reject 3**
- 最终记录：`STEP08-OWNER-DECISIONS.json`、`STEP08-RESOLVED.json`、`PRD-PILOT-01.md` §10、`DECISION_LOG.md` `DEC-047`

裁决方式：每个 decisionKey 选 A / B / C；或回复“全部按建议”。本文件保留选项对照，实际裁决以 JSON 和 PRD Review Log 为准。

## D-RETAIL-OUTBOUND-SCOPE

覆盖：`DEMAND-001`、`ACCEPTANCE-001`

问题：§3.2 写“本期不做零售订单”，§8.1 又要求验“零售出库后馆配池不变”，验收入口冲突。

- A（建议）：本期不补零售出库入口；§8.1 只用测试夹具写零售流水，验收记录注明“只证两池数据隔离，不证零售链路”。
- B：本期补一个最小零售出库入口，纳入真实链路验收。
- C：删掉 §8.1 零售相关断言，本期只验馆配。

建议理由：与 §3.2 的本期范围一致，避免为了验收反向扩功能。

## D-D2-PURCHASE-FIELDS

覆盖：`DEMAND-002`、`BOUNDARY-009`

问题：§5.3 要求采购单带 `order_type=LIBRARY` 和 `batch_no` 占位；架构位静态核查称现有 4 张采购表都没有这两个字段。

- A（建议）：本期新增 `order_type`、`batch_no` 字段，走 migration；字段未就绪时流程明确阻断。
- B：不补字段，另立采购单—批次关联表。
- C：本期不做采购主链路，只保留阻断和错误提示。

建议理由：字段最少、链路最短；另立关联表会把试点扩大成采购模型改造。

## D-D3-MARC-RELEASE

覆盖：`DEMAND-004`

问题：§8.4 写了 MARC 可下发，但 D3 书目源未确认。

- A（建议）：本期只做适配器骨架和样例验收，不承诺“试点可下发”；D3 确认后再开真实来源验收。
- B：指定一个现有书目源，本期做试点下发。
- C：本期不做 MARC 导出。

建议理由：符合 §4.5“没有可用书目源只做骨架”的原文边界。

## D-CANCEL-RETURN-SCOPE

覆盖：`DEMAND-005`、`BOUNDARY-002`

问题：`returned` 标可选，权限矩阵没有取消/退货行；取消后释放失败的重试也没定义。

- A（建议）：本期支持“取消未出库订单 + 释放占用”；退货不入本期，出库后退货请求明确拒绝。
- B：取消和退货都入本期，补权限与库存回原池。
- C：取消也不做，只做正向订单流程。

建议理由：取消是订单主流程的必要失败路径；退货会引入出库后库存回写，超出试点。

## D-BATCH-SPLIT-SCOPE

覆盖：`BOUNDARY-001`

问题：状态机没有分批推进条件，订单行只有一个 `batch_id`；是否支持一单多批次、分批到货未定。

- A（建议）：本期不支持分批；一单一行一批次，到货不足停在 `received` 并提示缺口。
- B：本期支持分批，增加订单行—批次分配关系。
- C：允许一个批次覆盖多行，不做拆分。

建议理由：单批次足够跑通试点；分批会把分配、状态机和验收一起扩大。

## D-VARIANCE-CLOSE-SETTLE

覆盖：`BOUNDARY-007`

问题：有应收差异时，订单能否 `closed`、差异草稿能否结算，PRD 未定。

- A（建议）：有差异不自动关单；保留差异单，需结算员人工放行后才能结算。
- B：允许带差异关单，自动生成调整单。
- C：差异单只记录，不阻断关单和结算。

建议理由：金额差异不能由系统静默放行；人工放行是试点最小可控方案。

## D-B4-CONCURRENCY-FINDING

覆盖：`BOUNDARY-004`（验收位 reject / 架构位 accept）

问题：该条是“预占与出库都写负数流水”的重复发现，还是独立的并发抢批判据。

- A（建议）：不单列；把“两个订单各抢 6 册不超分配”并入 `DEMAND-003` 的验收用例。
- B：单列为独立并发验收条目，补进 §8。
- C：直接 reject，不增加并发用例。

建议理由：保留并发断言的价值，但不重复计一条 finding。

## 实际裁决

- `D-RETAIL=A`
- `D-D2=A`
- `D-D3=A`
- `D-CANCEL=A`
- `D-BATCH=A`
- `D-VARIANCE=A`
- `D-B4=A`

已执行：PRD `Review Log` 已写入；`DECISION_LOG.md` 已追加 `DEC-047`；Step 08 机器校验与计划状态见 `STEP-08-CHECK.md` / `STEP-08-ACCEPTANCE.json`。
