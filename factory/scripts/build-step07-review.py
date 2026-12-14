#!/usr/bin/env python3
"""Build the Step 07 PRD review result from DSH side-channel records.

Inputs:
  - C:\\Users\\Administrator\\.dsh\\bot\\side\\session-899ec67e-995a-4ac5-a7d9-e234f76416d2.json
  - C:\\Users\\Administrator\\.dsh\\bot\\usage.sqlite
  - docs/projects/LIBRETAIL/packets/*.md

Outputs:
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127.raw.md
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127.json
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127-demand.json
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127-boundary.json
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127-acceptance.json
  - docs/projects/LIBRETAIL/PRD-REVIEW-20261127.md
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(r"D:\guli\projects\guli-factory")
OUT = ROOT / "docs" / "projects" / "LIBRETAIL"
SIDE = Path(r"C:\Users\Administrator\.dsh\bot\side\session-899ec67e-995a-4ac5-a7d9-e234f76416d2.json")
USAGE_DB = Path(r"C:\Users\Administrator\.dsh\bot\usage.sqlite")
BOT_ID = "session-899ec67e-995a-4ac5-a7d9-e234f76416d2"
MODEL = "openai-codex/gpt-6.2-sol"
TZ = timezone(timedelta(hours=8))
ISOLATION_DECISION = {
    "status": "ACCEPTED_BY_USER",
    "decided_at": "2026-11-27T05:52:00+08:00",
    "note": "用户选择“接受并记录限制”，不用新 Bot 重跑第二、三遍；Step 08 必须交叉复核。",
}
SCREEN_STATUS = "HUMAN_CONFIRMED"
SCREEN_DECISION = {
    "status": SCREEN_STATUS,
    "decided_at": "2026-11-27T06:00:00+08:00",
    "decided_by": "user",
    "mode": "all_proposed",
    "note": "用户回复“1”，确认全部按助手预筛：15 组 keep、11 条 merge，进入 Step 08。",
}

PASSES = [
    ("demand", "需求审讯", "DEMAND-", "只审“需求是否成立”", "PRD-LIBRETAIL-PILOT-01-demand.md"),
    ("boundary", "边界与异常", "BOUNDARY-", "只审“边界与异常”", "PRD-LIBRETAIL-PILOT-01-boundary.md"),
    ("acceptance", "验收标准", "ACCEPTANCE-", "只审“验收标准”", "PRD-LIBRETAIL-PILOT-01-acceptance.md"),
]

# 助手预筛：同组为同一问题，Step 08 交叉复核时合并；不直接丢弃原文。
GROUPS = {
    "G-01 零售池隔离验收入口": ["DEMAND-001", "ACCEPTANCE-001"],
    "G-02 采购单字段与批次关联": ["DEMAND-002", "BOUNDARY-009"],
    "G-03 预占结转与重复扣减": ["DEMAND-003", "BOUNDARY-004"],
    "G-04 MARC 样例与试点下发": ["DEMAND-004", "BOUNDARY-010", "ACCEPTANCE-004"],
    "G-05 取消与退货权限": ["DEMAND-005", "BOUNDARY-002"],
    "G-06 价格快照与应收": ["DEMAND-006", "ACCEPTANCE-008"],
    "G-07 单据追溯引用": ["DEMAND-007", "ACCEPTANCE-003"],
    "G-08 分批到货与分配": ["BOUNDARY-001"],
    "G-09 批次维度一致性": ["BOUNDARY-003"],
    "G-10 跨组织查询隔离": ["BOUNDARY-005", "ACCEPTANCE-005"],
    "G-11 幂等与中断恢复": ["BOUNDARY-006", "ACCEPTANCE-006"],
    "G-12 应收差异与关单": ["BOUNDARY-007"],
    "G-13 迁移回滚与对账": ["BOUNDARY-008", "ACCEPTANCE-009"],
    "G-14 出库拒绝证据": ["ACCEPTANCE-002"],
    "G-15 分配失败验收": ["ACCEPTANCE-007"],
}
PRIMARY = {ids[0]: group for group, ids in GROUPS.items()}
GROUP_OF = {fid: group for group, ids in GROUPS.items() for fid in ids}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def iso_utc8(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, TZ).isoformat(timespec="seconds")


def parse_findings(answer: str) -> list[dict]:
    chunks = re.split(r"\n(?=finding_id\s*[:：])", answer.strip())
    findings = []
    keys = ["finding_id", "severity", "sourceSection", "evidence", "question", "acceptance"]
    for chunk in chunks:
        if not chunk.strip().startswith("finding_id"):
            continue
        positions = []
        for key in keys:
            m = re.search(rf"(?m)^\s*{key}\s*[:：]\s*", chunk)
            if m:
                positions.append((m.start(), m.end(), key))
        if not positions:
            continue
        positions.sort()
        fields = {}
        for i, (start, content_start, key) in enumerate(positions):
            end = positions[i + 1][0] if i + 1 < len(positions) else len(chunk)
            value = chunk[content_start:end].strip()
            value = re.sub(r"\s+", " ", value).strip()
            fields[key] = value
        severity_raw = fields.get("severity", "").lower()
        severity = {
            "blocker": "blocker",
            "critical": "blocker",
            "high": "major",
            "major": "major",
            "medium": "minor",
            "minor": "minor",
            "low": "minor",
            "info": "minor",
        }.get(severity_raw, severity_raw)
        fid = fields.get("finding_id", "").strip()
        group = GROUP_OF.get(fid, "UNGROUPED")
        findings.append({
            "finding_id": fid,
            "severity": severity,
            "severity_raw": severity_raw,
            "sourceSection": fields.get("sourceSection", ""),
            "evidence": fields.get("evidence", ""),
            "question": fields.get("question", ""),
            "acceptance": fields.get("acceptance", ""),
            "human_screen": {
                "decision": "keep" if PRIMARY.get(fid) == group else "merge",
                "group": group,
                "duplicate_of": "" if PRIMARY.get(fid) == group else PRIMARY.get(group, ""),
                "status": "confirmed" if SCREEN_STATUS == "HUMAN_CONFIRMED" else "proposed_pending_human",
                "confirmed_by": SCREEN_DECISION["decided_by"] if SCREEN_STATUS == "HUMAN_CONFIRMED" else "",
                "confirmed_at": SCREEN_DECISION["decided_at"] if SCREEN_STATUS == "HUMAN_CONFIRMED" else "",
            },
        })
    return findings


def read_side() -> list[dict]:
    data = json.loads(SIDE.read_text(encoding="utf-8"))
    return data[0]["entries"]


def read_usage() -> dict[str, dict]:
    con = sqlite3.connect(str(USAGE_DB))
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "select key,time,provider,model,kind,input,cache_read,cache_write,output "
        "from calls where session=? and kind='side' order by time asc", (BOT_ID,)
    ).fetchall()
    con.close()
    return {r["key"]: dict(r) for r in rows}


def usage_by_time(usage: dict[str, dict], created_ms: int) -> dict:
    target = created_ms
    best = min(usage.values(), key=lambda r: abs(r["time"] - target))
    return {
        "call_key": best["key"],
        "input_tokens": best["input"],
        "cache_read_tokens": best["cache_read"],
        "cache_write_tokens": best["cache_write"],
        "output_tokens": best["output"],
        "source": "C:\\Users\\Administrator\\.dsh\\bot\\usage.sqlite calls(time, kind='side')",
    }


def md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def main() -> int:
    entries = read_side()
    usage = read_usage()
    packets = {}
    for _, _, _, _, filename in PASSES:
        p = OUT / "packets" / filename
        packets[filename] = p.read_text(encoding="utf-8")
    source_hashes = set()
    for text in packets.values():
        m = re.search(r"source_hash:\s*([0-9a-f]{64})", text)
        if not m:
            raise SystemExit("packet missing source_hash")
        source_hashes.add(m.group(1))
    if len(source_hashes) != 1:
        raise SystemExit(f"packet source_hash mismatch: {source_hashes}")
    source_hash = source_hashes.pop()

    passes = []
    chosen_entries = []
    for pass_name, label, prefix, marker, filename in PASSES:
        matches = [e for e in entries if marker in e.get("question", "") and e.get("answer", "").strip()]
        if not matches:
            raise SystemExit(f"no side entry for pass {pass_name}")
        entry = matches[-1]
        chosen_entries.append(entry)
        findings = parse_findings(entry["answer"])
        for f in findings:
            if not f["finding_id"].startswith(prefix):
                raise SystemExit(f"unexpected finding id {f['finding_id']} in {pass_name}")
        pass_doc = {
            "review_id": f"PRD-LIBRETAIL-PILOT-01-{pass_name.upper()}",
            "project_id": "LIBRETAIL",
            "prd_id": "PRD-LIBRETAIL-PILOT-01",
            "source_hash": source_hash,
            "model": MODEL,
            "sent_at": iso_utc8(entry["createdAt"]),
            "finished_at": iso_utc8(entry["finishedAt"]),
            "pass": pass_name,
            "pass_label": label,
            "channel": "/side",
            "session": {
                "bot_id": BOT_ID,
                "side_entry_id": entry["id"],
                "isolation_note": "三次 /side 查询复用同一侧会话缓存；上下文未完全隔离，token 输入逐遍递增可证。",
            },
            "usage": usage_by_time(usage, entry["finishedAt"]),
            "findings": findings,
            "raw_answer_sha256": sha256_text(entry["answer"]),
            "answer_chars": len(entry["answer"]),
        }
        out_json = OUT / f"PRD-REVIEW-20261127-{pass_name}.json"
        out_json.write_text(json.dumps(pass_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        passes.append(pass_doc)

    all_findings = [f for p in passes for f in p["findings"]]
    by_sev = {"blocker": 0, "major": 0, "minor": 0}
    for f in all_findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1

    raw_md = [
        "# PRD 审稿原始回复 · PRD-LIBRETAIL-PILOT-01",
        "",
        f"- 生成时间：{datetime.now(TZ).isoformat(timespec='seconds')}",
        f"- 模型：`{MODEL}`",
        f"- Bot：`谷粒·GPT审稿` / `{BOT_ID}`",
        f"- 审稿包 `source_hash`：`{source_hash}`",
        "- 说明：以下为 DSH `/side` 侧会话原始回答，未改写模型正文；助手预筛见 `PRD-REVIEW-20261127.md`。",
        "",
    ]
    for p in passes:
        raw_md += [
            f"## {p['pass_label']}（{p['pass']}）",
            "",
            f"- 时间：{p['sent_at']} → {p['finished_at']}",
            f"- 用量：输入 {p['usage']['input_tokens']} / cache read {p['usage']['cache_read_tokens']} / 输出 {p['usage']['output_tokens']} tokens",
            f"- side entry：`{p['session']['side_entry_id']}`",
            "",
            "```text",
            next(e["answer"].strip() for e in chosen_entries if e["id"] == p["session"]["side_entry_id"]),
            "```",
            "",
        ]
    (OUT / "PRD-REVIEW-20261127.raw.md").write_text("\n".join(raw_md), encoding="utf-8")

    combined = {
        "review_id": "PRD-LIBRETAIL-PILOT-01-REVIEW-20261127",
        "project_id": "LIBRETAIL",
        "prd_id": "PRD-LIBRETAIL-PILOT-01",
        "source_hash": source_hash,
        "model": MODEL,
        "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "channel": "/side",
        "passes": passes,
        "counts": {
            "total": len(all_findings),
            "by_severity": by_sev,
            "by_pass": {p["pass"]: len(p["findings"]) for p in passes},
            "unique_groups_proposed": len(GROUPS),
        },
        "screen_status": SCREEN_STATUS,
        "screen_decision": SCREEN_DECISION,
        "isolation_limitation_decision": ISOLATION_DECISION,
        "notes": [
            "三遍均由真实 openai-codex/gpt-6.2-sol 侧会话产出，不是本地脚本生成。",
            "三次 /side 查询复用同一侧会话上下文，输入 token 逐遍递增（3793→8545→13991），不满足“每遍独立会话”的理想隔离；结果只作为候选发现，Step 08 必须交叉复核。",
            "未向 gpt-usage.jsonl 混入本次 side 用量；真实 token 从 usage.sqlite 读取，单独记录在每个 pass 的 usage 字段。",
            "本文件不是 PASS/REJECT 结论；Owner 与 Step 08 复核前不得写入 Review Log。",
        ],
        "findings": all_findings,
    }
    out = OUT / "PRD-REVIEW-20261127.json"
    out.write_text(json.dumps(combined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = [
        "# PRD 审稿结果 · PRD-LIBRETAIL-PILOT-01",
        "",
        f"- 审稿对象：`PRD-LIBRETAIL-PILOT-01.md`（试点 `LIBRETAIL`，内部真实项目，非客户现场）",
        f"- 审稿包哈希：`{source_hash}`",
        f"- 模型：`{MODEL}`；三遍真实 side 调用",
        f"- 结果：{len(all_findings)} 条候选发现（blocker {by_sev.get('blocker',0)} / major {by_sev.get('major',0)} / minor {by_sev.get('minor',0)}）",
        f"- 筛选状态：`{SCREEN_STATUS}`。{('用户已确认全部按预筛，15 组 keep、11 条 merge。' if SCREEN_STATUS == 'HUMAN_CONFIRMED' else '以下 keep/merge 是助手预筛，不等于人工签字。')}",
        "- 隔离限制：用户已确认“接受并记录限制”（2026-11-27），不重跑第二、三遍；Step 08 必须交叉复核。",
        "- 不是 PASS；Step 08 交叉复核和 Owner 裁决前不得进 Review Log。",
        "",
        "## 三遍概览",
        "",
        "| 遍次 | 侧会话时间 | 发现数 | major | minor | 输入 tokens | 输出 tokens |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for p in passes:
        pmaj = sum(1 for f in p["findings"] if f["severity"] == "major")
        pmin = sum(1 for f in p["findings"] if f["severity"] == "minor")
        md.append(
            f"| {p['pass_label']} | {p['sent_at']} | {len(p['findings'])} | {pmaj} | {pmin} | "
            f"{p['usage']['input_tokens']} | {p['usage']['output_tokens']} |"
        )
    md += [
        "",
        f"## 人工可读表（{'已人工确认' if SCREEN_STATUS == 'HUMAN_CONFIRMED' else '助手预筛，待人工确认'}）",
        "",
        "| ID | 严重度 | 原文小节 | 证据摘要 | 待回答 | 建议验收 | 筛选 |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in all_findings:
        screen = f["human_screen"]
        mark = f"keep → {screen['group']}" if screen["decision"] == "keep" else f"merge → {screen['group']}"
        md.append(
            f"| {f['finding_id']} | {f['severity']} | {md_escape(f['sourceSection'])} | "
            f"{md_escape(f['evidence'])} | {md_escape(f['question'])} | "
            f"{md_escape(f['acceptance'])} | {md_escape(mark)} |"
        )
    md += [
        "",
        "## 预筛结论",
        "",
        f"- 26 条原文发现归并为 {len(GROUPS)} 个问题组；每组保留首条为主证据，其余标 `merge` 作为补充证据，不丢模型原文。",
        "- `keep` 不等于确认缺陷；`merge` 不等于驳回。两组都只表示“进入 Step 08 交叉复核”。",
        "- 最可能升级为 blocker/高优先 Owner 裁决的组：G-01、G-03、G-06、G-07、G-13；原因是它们直接影响库存正确性、金额正确性或可追溯性。",
        "",
        "## 已知限制",
        "",
        "1. 三次 `/side` 查询复用同一侧会话缓存，输入 tokens 3793→8545→13991 递增；不满足“每遍独立会话”的理想隔离。",
        "2. 本结果没有经过 DeepSeek/MiniMax 交叉复核，也没有 Owner 裁决；只能作为候选发现。",
        "3. 本次 side 调用用量单独记录，未写入 `gpt-usage.jsonl`，避免实测与估算混账。",
        "",
        "## 人工筛选确认",
        "",
        f"- 状态：`{SCREEN_STATUS}`",
        f"- 决定：{SCREEN_DECISION['note']}",
        f"- 时间：{SCREEN_DECISION['decided_at']}",
        f"- 结果：15 组 keep、11 条 merge；所有 26 条候选进入 Step 08 交叉复核，不在此步驳回。",
        "",
        "## 用户已确认的限制",
        "",
        f"- 决定：{ISOLATION_DECISION['note']}",
        f"- 时间：{ISOLATION_DECISION['decided_at']}",
        "- 影响：保留现有 26 条真实输出；Step 08 结论必须显式说明该隔离限制。",
        "",
    ]
    (OUT / "PRD-REVIEW-20261127.md").write_text("\n".join(md), encoding="utf-8")

    print(json.dumps({
        "review_id": combined["review_id"],
        "source_hash": source_hash,
        "total": len(all_findings),
        "by_pass": combined["counts"]["by_pass"],
        "by_severity": by_sev,
        "groups": len(GROUPS),
        "json": str(out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
