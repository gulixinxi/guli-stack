"""把群里已经发生的复审回复收回来入账（不重发提示词）。

用途：cmd_review 那一轮因为等待逻辑判错而没收到的裁决，用本脚本补收，避免"Bot 已经判了、
账本还空着"。判据与 taskctl 一致：read_chat(group) 里 kind=bot 且 time>=after，取最后一条，
必须是含 verdict 的 JSON。

用法：
    python scripts/geo_harvest_review.py --task GULI-GEO-001 --group 谷粒-GEO运营 \
        --after 1797155956249 --reviewer GPT --model gpt-6.1-terra
（after 就是 review_send.json 里的 payload.after）
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mcp_client as mc  # noqa: E402
import taskctl as T  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--group", required=True)
    ap.add_argument("--after", type=int, default=0)
    ap.add_argument("--reviewer", default="GPT")
    ap.add_argument("--model", default="gpt-6.1-terra")
    a = ap.parse_args(argv[1:])

    con = T.connect()
    task = T.get_task(con, a.task)
    at = T.get_attempt(con, a.task)
    ev = Path(at.get("evidence_dir") or T.evidence_dir(a.task, at["attempt_id"]))

    wp, raw = mc.tool_text("read_chat", {"group": a.group})
    msgs = [m for m in (wp.get("messages") or [])
            if m.get("kind") == "bot" and (m.get("time") or 0) >= a.after]
    picked = [m for m in msgs if m.get("from") == a.reviewer] or msgs
    if not picked:
        print(f"[FAIL] {a.group} 里没有 {a.reviewer} 在 {a.after} 之后的新回复")
        return 2

    reply = picked[-1]
    try:
        verdict_obj = T._parse_json_block(reply.get("text", ""))
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] 回复不是 JSON: {exc}")
        return 2

    verdict = str(verdict_obj.get("verdict", "")).upper()
    reasons = verdict_obj.get("reasons") or []
    if isinstance(reasons, str):
        reasons = [reasons]
    prints = T.deliverables_fingerprint(at.get("output_files") or [])
    review = {
        "task_id": task["task_id"], "attempt_id": at["attempt_id"],
        "reviewer": reply.get("from") or a.reviewer, "reviewer_model": a.model,
        "verdict": verdict, "reasons": reasons, "checked": verdict_obj.get("checked") or [],
        "raw_reply": reply.get("text", ""),
        "reply_at": datetime.fromtimestamp((reply.get("time") or 0) / 1000).astimezone().isoformat(timespec="seconds"),
        "channel": "mcp-group-harvest", "group": a.group,
        "prompt_sha256": T.sha256_file(ev / "mcp" / "review_prompt.txt") if (ev / "mcp" / "review_prompt.txt").exists() else None,
        "reviewed_files": prints,
    }
    T.write_json(ev / "review.json", review)
    T.ledger_append(task["task_id"], at["attempt_id"], "review_reply", f"reviewer:{review['reviewer']}",
                    {"verdict": verdict, "reasons": reasons, "checked": review["checked"],
                     "review_sha256": T.sha256_file(ev / "review.json"), "reply_at": review["reply_at"],
                     "harvested": True})
    T.apply_review(con, task, verdict, reasons, review["reviewer"], a.model)
    print(f"[{'OK' if verdict == 'PASS' else 'REJECT'}] {a.task} 复审 {verdict}（{review['reviewer']} / {a.model}）")
    for r in reasons:
        print(f"  - {r}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))