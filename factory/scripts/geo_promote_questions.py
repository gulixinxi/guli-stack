"""把执行器产出的题库 JSON 落到 data/geo/questions.json，并重算 sha256。

为什么要有这一步：直连执行器只把结果写在证据目录，不能直接改仓库；
而 `hash` 字段不能信模型自报——A02 自报的 64 位十六进制在四种规范化口径下
都复算不上，属于伪造值。所以哈希一律由本脚本按固定口径重算。

用法：
    python scripts/geo_promote_questions.py evidence/GULI-GEO-001/A02/work/result_from_executor.json \\
        --task GULI-GEO-001 --attempt A06
给了 --task/--attempt 就先把改前基线写进该 attempt 证据（复审要核"改了什么"）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "geo", "questions.json")
FIELDS = ("id", "category", "question", "level")
LEVELS = {"normal", "observe", "competition", "pending_fact"}
# 执行器偶尔把分类写成英文；题库口径只认中文四值，归位时统一映射，并记下发生过映射。
CATEGORY_MAP = {
    "brand": "品牌",
    "product": "品类", "category": "品类", "variety": "品类",
    "geo": "地域", "region": "地域", "local": "地域",
    "compare": "对比", "comparison": "对比", "versus": "对比",
}
CATEGORIES = {"品牌", "品类", "地域", "对比"}


def canonical(questions: list[dict]) -> str:
    """固定口径：只取四个字段，按 id 排序，键排序，紧凑分隔符，UTF-8。"""
    rows = [{k: q.get(k) for k in FIELDS} for q in questions]
    rows.sort(key=lambda q: q["id"])
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("src", nargs="?")
    ap.add_argument("--task", default="")
    ap.add_argument("--attempt", default="")
    args = ap.parse_args(argv[1:])
    if not args.src:
        print("用法: python scripts/geo_promote_questions.py <result.json> [--task ID --attempt A0N]")
        return 2
    src = args.src
    with open(src, encoding="utf-8") as fh:
        data = json.load(fh)

    questions = data.get("questions") or []
    if len(questions) != 80:
        print(f"[ERR] 题数 {len(questions)}，要求 80")
        return 1

    normalized = 0
    for q in questions:
        raw = (q.get("category") or "").strip()
        if raw in CATEGORIES:
            continue
        mapped = CATEGORY_MAP.get(raw.lower())
        if not mapped:
            print(f"[ERR] {q.get('id')} 分类无法识别: {raw!r}")
            return 1
        q["category"] = mapped
        normalized += 1

    ids = [q["id"] for q in questions]
    if len(set(ids)) != len(ids):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        print(f"[ERR] 题号重复: {dup}")
        return 1

    bad = [q["id"] for q in questions if q.get("level") not in LEVELS]
    if bad:
        print(f"[ERR] level 取值非法: {bad[:5]}")
        return 1
    missing = [q["id"] for q in questions if not all(k in q for k in FIELDS)]
    if missing:
        print(f"[ERR] 字段缺失: {missing[:5]}")
        return 1

    digest = hashlib.sha256(canonical(questions).encode("utf-8")).hexdigest()
    declared = data.get("hash")
    payload = {
        "version": data.get("version", 1),
        "hash": digest,
        "hash_algorithm": "sha256",
        "hash_scope": "questions 按 id 排序、只取 id/category/question/level、键排序、紧凑分隔符、UTF-8",
        "hash_source": "scripts/geo_promote_questions.py 重算",
        "executor_declared_hash": declared,
        "executor_declared_hash_valid": bool(declared and declared.lower() == digest),
        "category_normalized": normalized,
        "counts": data.get("counts"),
        "questions": questions,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if args.task and args.attempt:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from geo_baseline import capture  # noqa: PLC0415

        capture([OUT], task=args.task, attempt=args.attempt, note="题库归位前基线")
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(f"[OK] 写出 {os.path.relpath(OUT, ROOT)}")
    if args.task and args.attempt:
        from geo_baseline import record_change, record_delivery  # noqa: PLC0415

        record_change([OUT], task=args.task, attempt=args.attempt,
                      note="题库 v1 归位：只写 data/geo/questions.json，未改 PRD、未建库")
        record_delivery([OUT], task=args.task, attempt=args.attempt)
        # 复审常问"执行器自报的 hash 是什么口径、凭什么作废"，单独留一份对账凭据
        import time as _t  # noqa: PLC0415

        ev = os.path.join(ROOT, "evidence", args.task, args.attempt)
        recon = {
            "task_id": args.task, "attempt_id": args.attempt,
            "at": _t.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "executor_declared_hash": declared,
            "declared_hash_scope": "未声明（执行器未给出规范化口径，无法复算）",
            "recomputed_hash": digest,
            "recomputed_scope": payload["hash_scope"],
            "recompute_tool": "scripts/geo_promote_questions.py",
            "source_result": os.path.abspath(src),
            "verdict": "declared_void" if not payload["executor_declared_hash_valid"] else "consistent",
            "note": ("执行器自报值与按声明口径复算值不一致，且未给出可比对的规范化范围；"
                     "验收以本脚本复算值为准，自报值仅作过程留痕。" if not payload["executor_declared_hash_valid"]
                     else "自报值与复算值一致，可直接采用。"),
        }
        with open(os.path.join(ev, "hash_reconciliation.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(recon, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        print(f"[HASH] 自报 {str(declared)[:12]}… → 复算 {digest[:12]}…（{recon['verdict']}）")
    print(f"     sha256 = {digest}")
    print(f"     执行器自报 = {declared}（{'一致' if payload['executor_declared_hash_valid'] else '不一致，已作废'}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))