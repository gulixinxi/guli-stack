import json, hashlib, re, datetime
from pathlib import Path

ROOT = Path(r"D:\guli\projects\guli-factory\docs\projects\LIBRETAIL")
REVIEW = ROOT / "PRD-REVIEW-20261127.json"
VERIFY = ROOT / "STEP08-REVIEW-VERIFY.md"
ARCH = ROOT / "STEP08-REVIEW-ARCH.md"
OUT_JSON = ROOT / "STEP08-MERGE.json"
OUT_MD = ROOT / "STEP08-MERGE.md"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()

def load_jsonl(p):
    rows = []
    bad = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s or not s.startswith("{"):
            continue
        try:
            rows.append(json.loads(s))
        except Exception as e:
            bad.append({"line": n, "error": str(e), "text": s[:120]})
    return rows, bad

src = json.loads(REVIEW.read_text(encoding="utf-8"))
cands = {x["finding_id"]: x for x in src["findings"]}
expect = set(cands)
verify, vb = load_jsonl(VERIFY)
arch, ab = load_jsonl(ARCH)
assert not vb and not ab, (vb, ab)
assert len(verify) == 26 and len(arch) == 26, (len(verify), len(arch))
assert {x["finding_id"] for x in verify} == expect, "verify coverage mismatch"
assert {x["finding_id"] for x in arch} == expect, "arch coverage mismatch"
assert len({x["finding_id"] for x in verify}) == 26
assert len({x["finding_id"] for x in arch}) == 26

FIELDS = ["finding_id","verdict","reason","evidence_anchor","fact_conflict","executable"]
VERDICTS = {"accept","reject","needs-owner"}
for name, rows in (("verify", verify), ("arch", arch)):
    for r in rows:
        for f in FIELDS:
            assert f in r and isinstance(r[f], str) and r[f].strip(), f"{name} {r.get('finding_id')} missing {f}"
        assert r["verdict"] in VERDICTS, f"{name} bad verdict {r['verdict']}"

ver = {x["finding_id"]: x for x in verify}
arc = {x["finding_id"]: x for x in arch}

DECISION = {
    "DEMAND-001":"D-RETAIL-OUTBOUND-SCOPE",
    "ACCEPTANCE-001":"D-RETAIL-OUTBOUND-SCOPE",
    "DEMAND-002":"D-D2-PURCHASE-FIELDS",
    "BOUNDARY-009":"D-D2-PURCHASE-FIELDS",
    "DEMAND-004":"D-D3-MARC-RELEASE",
    "DEMAND-005":"D-CANCEL-RETURN-SCOPE",
    "BOUNDARY-002":"D-CANCEL-RETURN-SCOPE",
    "BOUNDARY-001":"D-BATCH-SPLIT-SCOPE",
    "BOUNDARY-007":"D-VARIANCE-CLOSE-SETTLE",
    "BOUNDARY-004":"D-B4-CONCURRENCY-FINDING",
}

out = []
for fid in sorted(expect, key=lambda s: (s.split("-")[0], int(s.split("-")[1]))):
    c, v, a = cands[fid], ver[fid], arc[fid]
    if v["verdict"] == a["verdict"]:
        merged = v["verdict"]
        rule = "both-same"
        if merged == "accept":
            label = "两方均 accept"
        elif merged == "reject":
            label = "两方均 reject"
        else:
            label = "两方均 needs-owner"
    else:
        merged = "needs-owner"
        rule = "reviewer-conflict"
        label = f"复核分歧：验收={v['verdict']} / 架构={a['verdict']}"
    rec = {
        "finding_id": fid,
        "severity": c["severity"],
        "sourceSection": c["sourceSection"],
        "verify_verdict": v["verdict"],
        "arch_verdict": a["verdict"],
        "merged_verdict": merged,
        "merge_rule": rule,
        "merge_label": label,
        "merged_reason": (v["reason"] if merged == "needs-owner" and v["verdict"] == "needs-owner" else a["reason"]) if rule == "both-same" else f"验收：{v['reason']}；架构：{a['reason']}",
        "evidence_anchor": v["evidence_anchor"],
        "arch_evidence_anchor": a["evidence_anchor"],
        "fact_conflict": a["fact_conflict"] if a["fact_conflict"] != "none" else v["fact_conflict"],
        "executable": a["executable"] if a["executable"] != "partial" else v["executable"],
        "acceptance": c.get("acceptance",""),
        "decisionKey": DECISION.get(fid,"") if merged == "needs-owner" else "",
        "owner_status": "pending" if merged == "needs-owner" else "not-required",
    }
    if merged == "reject":
        rec["reject_basis"] = "重复项，保留主证据，不单列验收"
    out.append(rec)

counts = {k: sum(1 for x in out if x["merged_verdict"] == k) for k in ("accept","reject","needs-owner")}
keys = sorted({x["decisionKey"] for x in out if x["decisionKey"]})
payload = {
    "review_id": "STEP08-MERGE-20261127",
    "prd_id": src["prd_id"],
    "project_id": src["project_id"],
    "source_hash": src["source_hash"],
    "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"),
    "inputs": {
        "verify": {"file": VERIFY.name, "sha256": sha(VERIFY), "model": "deepseek-account/deepseek-flash", "rows": 26},
        "arch": {"file": ARCH.name, "sha256": sha(ARCH), "model": "minimax-api/MiniMax-M3.1-Flash", "rows": 26},
        "step07": {"file": REVIEW.name, "sha256": sha(REVIEW), "findings": 26},
    },
    "merge_policy": {
        "accept": "两方均 accept",
        "reject": "两方均 reject",
        "needs-owner": "两方均 needs-owner，或两方 verdict 不一致",
        "note": "模型原文不是证据；accept 必须保留 PRD 原文锚点与建议验收。"
    },
    "counts": counts,
    "owner_decision_keys": keys,
    "findings": out,
}
OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

lines = [
    "# Step 08 交叉复核合并表",
    "",
    f"- PRD：`{src['prd_id']}`，source_hash `{src['source_hash']}`",
    f"- 验收位：`STEP08-REVIEW-VERIFY.md`，26 条，SHA256 `{sha(VERIFY)}`",
    f"- 架构位：`STEP08-REVIEW-ARCH.md`，26 条，SHA256 `{sha(ARCH)}`",
    f"- 合并：accept {counts['accept']} / reject {counts['reject']} / needs-owner {counts['needs-owner']}",
    f"- Owner 决策组：{len(keys)} 个；覆盖 {counts['needs-owner']} 条",
    "",
    "合并规则：两方同判则沿用；任一方不同判则进 `needs-owner`。`reject` 只用于重复项，保留主证据，不单列验收。",
    "",
    "## 逐条结论",
    "",
    "| ID | 严重度 | 验收位 | 架构位 | 合并 | 理由 | decisionKey |",
    "|---|---|---|---|---|---|---|",
]
for x in out:
    reason = x["merged_reason"].replace("|","／").replace("\n"," ")
    lines.append(f"| {x['finding_id']} | {x['severity']} | {x['verify_verdict']} | {x['arch_verdict']} | **{x['merged_verdict']}** | {reason} | {x['decisionKey'] or '-'} |")
lines += ["", "## 需要 Owner 裁决的条目", ""]
for x in out:
    if x["merged_verdict"] == "needs-owner":
        lines.append(f"### {x['finding_id']} · {x['decisionKey']}")
        lines.append("")
        lines.append(f"- 原文锚点：{x['evidence_anchor']}")
        lines.append(f"- 建议验收：{x['acceptance']}")
        lines.append(f"- 合并理由：{x['merged_reason']}")
        lines.append("")
lines += ["## 重复项（reject）", ""]
for x in out:
    if x["merged_verdict"] == "reject":
        lines.append(f"- `{x['finding_id']}`：{x['merged_reason']}")
OUT_MD.write_text("\n".join(lines)+"\n", encoding="utf-8")
print(json.dumps({"counts": counts,"keys":keys,"json_sha":sha(OUT_JSON),"md_sha":sha(OUT_MD)}, ensure_ascii=False))
