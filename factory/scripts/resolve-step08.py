import json, hashlib, datetime
from pathlib import Path

ROOT = Path(r"D:\guli\projects\guli-factory\docs\projects\LIBRETAIL")
MERGE = ROOT / "STEP08-MERGE.json"
PRD = ROOT / "PRD-PILOT-01.md"
DEC_JSON = ROOT / "STEP08-OWNER-DECISIONS.json"
RESOLVED = ROOT / "STEP08-RESOLVED.json"

def sha_bytes(p): return hashlib.sha256(p.read_bytes()).hexdigest().upper()

merge = json.loads(MERGE.read_text(encoding="utf-8"))
pre_prd_sha = sha_bytes(PRD)
assert pre_prd_sha == "D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452"
assert merge["counts"] == {"accept":14,"reject":2,"needs-owner":10}
assert len(merge["findings"]) == 26

AT = "2026-11-27T06:24:20+08:00"
DECISIONS = [
    {
        "decisionKey":"D-RETAIL-OUTBOUND-SCOPE","choice":"A",
        "question":"§3.2 本期不做零售订单，§8.1 又要求验零售出库后馆配池不变，验收入口冲突。",
        "decision":"本期不新增零售出库入口。§8.1 的零售侧只允许用测试夹具写入扣减流水，验收结论限定为“两池数据隔离”，不得表述为零售出库链路已验证。",
        "affected_findings":["DEMAND-001","ACCEPTANCE-001"],
        "evidence":["STEP08-MERGE.md#D-RETAIL-OUTBOUND-SCOPE","PRD §3.2 本期不做","PRD §8.1 库存不串"],
    },
    {
        "decisionKey":"D-D2-PURCHASE-FIELDS","choice":"A",
        "question":"§5.3 要求采购单带 order_type 与 batch_no 占位；架构位静态核查称现有采购表无这两个字段。",
        "decision":"本期新增采购单 order_type 与 batch_no 字段并走 migration；字段未就绪时，采购需求到收货链路在对应步骤明确阻断，不得按 ISBN 猜测目标批次或库存池。",
        "affected_findings":["DEMAND-002","BOUNDARY-009"],
        "evidence":["STEP08-MERGE.md#D-D2-PURCHASE-FIELDS","PRD §5.3 步骤2","PRD §9 D2","STEP08-REVIEW-ARCH.md 静态核查"],
    },
    {
        "decisionKey":"D-D3-MARC-RELEASE","choice":"A",
        "question":"§8.4 写了 MARC 可下发，但 D3 书目源未确认。",
        "decision":"本期只交付书目适配器骨架和样例级验收；D3 未确认前不承诺试点 MARC 可下发，不把样例当成真实来源验证。",
        "affected_findings":["DEMAND-004"],
        "evidence":["STEP08-MERGE.md#D-D3-MARC-RELEASE","PRD §4.5","PRD §8.4","PRD §9 D3"],
    },
    {
        "decisionKey":"D-CANCEL-RETURN-SCOPE","choice":"A",
        "question":"returned 标可选，权限矩阵没有取消/退货行；取消后释放失败的重试未定义。",
        "decision":"本期支持取消未出库订单并释放占用；退货不入本期，出库后退货请求明确拒绝且不改库存。",
        "affected_findings":["DEMAND-005","BOUNDARY-002"],
        "evidence":["STEP08-MERGE.md#D-CANCEL-RETURN-SCOPE","PRD §5.1","PRD §5.2","PRD §6.2"],
    },
    {
        "decisionKey":"D-BATCH-SPLIT-SCOPE","choice":"A",
        "question":"状态机没有分批推进条件，订单行只有一个 batch_id，是否支持一单多批次未定。",
        "decision":"本期不支持一单多批次或分批到货；一行一批次，到货不足停在 received 并提示缺口；批次拆分留到下期。",
        "affected_findings":["BOUNDARY-001"],
        "evidence":["STEP08-MERGE.md#D-BATCH-SPLIT-SCOPE","PRD §5.1","PRD §6.1"],
    },
    {
        "decisionKey":"D-VARIANCE-CLOSE-SETTLE","choice":"A",
        "question":"有应收差异时，订单能否 closed、差异草稿能否结算，PRD 未定。",
        "decision":"有应收差异时不自动关单；保留差异单，须结算员人工放行后才能结算；本期不做自动调整单。",
        "affected_findings":["BOUNDARY-007"],
        "evidence":["STEP08-MERGE.md#D-VARIANCE-CLOSE-SETTLE","PRD §5.1","PRD §5.3","PRD §7","PRD §8.5"],
    },
    {
        "decisionKey":"D-B4-CONCURRENCY-FINDING","choice":"A",
        "question":"BOUNDARY-004 是 DEMAND-003 的重复发现，还是独立的并发抢批判据。",
        "decision":"BOUNDARY-004 不单列为独立 finding；其并发断言并入 DEMAND-003 的验收用例：两个订单各抢 6 册不超分配，失败请求不留下部分占用。",
        "affected_findings":["BOUNDARY-004"],
        "evidence":["STEP08-MERGE.md#D-B4-CONCURRENCY-FINDING","PRD §5.2","PRD §7","PRD §8.2"],
    },
]
for d in DECISIONS:
    d.update({"decidedBy":"Owner","decidedAt":AT,"status":"active"})
assert {d["decisionKey"] for d in DECISIONS} == set(merge["owner_decision_keys"])
covered = {f for d in DECISIONS for f in d["affected_findings"]}
owner_ids = {x["finding_id"] for x in merge["findings"] if x["merged_verdict"]=="needs-owner"}
assert covered == owner_ids, (covered, owner_ids)
DEC_JSON.write_text(json.dumps({"review_id":"STEP08-OWNER-DECISIONS-20261127","decidedBy":"Owner","decidedAt":AT,"decisions":DECISIONS}, ensure_ascii=False, indent=2), encoding="utf-8")

by_id = {x["finding_id"]: x for x in merge["findings"]}
for fid, x in by_id.items():
    x["final_verdict"] = "accept" if x["merged_verdict"]=="accept" else ("reject" if x["merged_verdict"]=="reject" else "")
    x["final_note"] = "两方一致" if x["merged_verdict"]!="needs-owner" else ""
    if x["merged_verdict"]=="needs-owner":
        if fid == "BOUNDARY-004":
            x["final_verdict"]="reject"
            x["final_note"]="B4=A：并入 DEMAND-003，不单列"
            x["resolution"]="merged-into-DEMAND-003"
        else:
            x["final_verdict"]="accept"
            x["final_note"]="Owner 已裁决，按 decisionKey 限定范围"
            x["resolution"]="owner-scoped"
assert all(x["final_verdict"] in ("accept","reject") for x in by_id.values())
counts = {k:sum(1 for x in by_id.values() if x["final_verdict"]==k) for k in ("accept","reject")}
res = {
    "review_id":"STEP08-RESOLVED-20261127",
    "prd_id":merge["prd_id"],
    "reviewed_source_hash":pre_prd_sha,
    "generated_at":AT,
    "pre_owner_counts":merge["counts"],
    "final_counts":counts,
    "owner_decisions":"STEP08-OWNER-DECISIONS.json",
    "findings":list(by_id.values()),
    "decisions":DECISIONS,
}
RESOLVED.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

# append PRD Review Log
prd_text = PRD.read_text(encoding="utf-8")
if "STEP08-MERGE-20261127" in prd_text:
    raise SystemExit("PRD Review Log already present; refusing to append duplicate")
rows = []
for fid in sorted(by_id, key=lambda s:(s.split("-")[0], int(s.split("-")[1]))):
    x = by_id[fid]
    reason = x["merged_reason"].replace("|","／").replace("\n"," ")
    if len(reason)>110: reason=reason[:108]+"…"
    tag = x.get("decisionKey") if x["merged_verdict"]=="needs-owner" else "—"
    if fid=="BOUNDARY-004": tag += "（并入 DEMAND-003）"
    rows.append(f"| {fid} | {x['severity']} | {x['merged_verdict']} | {x['final_verdict']} | {tag} | {reason} |")

dec_lines = []
for d in DECISIONS:
    dec_lines.append(f"- **{d['decisionKey']} = {d['choice']}**：{d['decision']}（覆盖 {', '.join(d['affected_findings'])}）")

log = f"""

## 10. Review Log

### 10.1 交叉复核结论（2026-11-27）

- `review_id`：`STEP08-MERGE-20261127`
- 被审 PRD 原文哈希：`{pre_prd_sha}`（Step 07 审稿至 Step 08 复核期间未改动正文；本节为追加日志）
- Step 07 候选：26 条，来源 `openai-codex/gpt-6.2-sol` 三遍 `/side`，见 `PRD-REVIEW-20261127.json`
- 验收位复核：26 条，`deepseek-account/deepseek-flash`，见 `STEP08-REVIEW-VERIFY.md`
- 架构位复核：26 条，`minimax-api/MiniMax-M3.1-Flash`，见 `STEP08-REVIEW-ARCH.md`
- 合并规则：两方同判沿用；任一方不同判进 `needs-owner`；`reject` 只用于重复项，保留主证据
- 复核前：accept 14 / reject 2 / needs-owner 10；22 条同判，4 条分歧
- Owner 裁决后：accept {counts['accept']} / reject {counts['reject']}
- Owner 决策：7 个 `decisionKey`，覆盖 10 条 `needs-owner`，见 `STEP08-OWNER-DECISIONS.json`

模型复核只作为意见，不作为验收证据。`accept` 条目均保留 PRD 原文锚点和建议验收；没有“模型说通过所以通过”。

### 10.2 逐条结论

| finding_id | 严重度 | 复核前 | 最终 | decisionKey | 依据摘要 |
|---|---|---|---|---|---|
{chr(10).join(rows)}

### 10.3 Owner 裁决

{chr(10).join(dec_lines)}

### 10.4 证据索引

- 合并表：`STEP08-MERGE.md` / `STEP08-MERGE.json`
- 复核原文：`STEP08-REVIEW-VERIFY.md` / `STEP08-REVIEW-ARCH.md`
- Owner 裁决：`STEP08-OWNER-DECISIONS.md` / `STEP08-OWNER-DECISIONS.json`
- 最终结论：`STEP08-RESOLVED.json`
- 决策记录：`DECISION_LOG.md` `DEC-047`
"""
PRD.write_text(prd_text.rstrip()+"\n"+log, encoding="utf-8")
print(json.dumps({"final_counts":counts,"prd_old_sha":pre_prd_sha,"prd_new_sha":sha_bytes(PRD),"resolved_sha":sha_bytes(RESOLVED),"decisions_sha":sha_bytes(DEC_JSON)}, ensure_ascii=False))
