#!/usr/bin/env python3
"""mock_executor.py — 本地假执行器（用于协议闭环自测，绝不冒充真实执行器）。

用途：在隔离工作区里做一次确定性的真实计算，产出交付物与机器回执，
让 taskctl 能验证「执行 → 回执 → 核验」这条链，而不依赖 Codex/MiniMax 额度。

明确边界：executor 字段固定为 "mock"；回执 source=executor-emitted（由本进程自产）。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_identity import collect  # noqa: E402


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def summarize(path: Path) -> dict:
    rows, total = 0, 0.0
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or "qty" not in reader.fieldnames:
            raise ValueError(f"{path.name}: 缺少 qty 列")
        for i, row in enumerate(reader, start=2):
            rows += 1
            try:
                total += float(row["qty"])
            except (TypeError, ValueError):
                raise ValueError(f"{path.name}: 第 {i} 行 qty 非数字: {row.get('qty')!r}")
    return {"file": path.name, "rows": rows, "qty_total": round(total, 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-file", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--executor", default="mock")
    args = ap.parse_args()

    workdir = Path(args.workdir).resolve()
    outdir = Path(args.outdir).resolve()
    task = json.loads(Path(args.task_file).read_text(encoding="utf-8"))
    started = now()
    result = {
        "task_id": task["task_id"],
        "attempt_id": task["attempt_id"],
        "executor": "mock",
        "exit_code": 0,
        "started_at": started,
        "finished_at": None,
        "outputs": [],
        "observed_identity": collect("mock"),
        "claimed_identity": {"agent": task.get("assigned_agent"), "declared_executor": args.executor},
        "stdout_sha256": None,
        "stderr_sha256": None,
        "source": "executor-emitted",
    }

    try:
        # 输入哈希自检：执行器不得在输入被改动的情况下继续跑
        for staged in task["input_files"]:
            p = Path(staged)
            expect = (task.get("input_hashes") or {}).get(p.name)
            if expect and sha256_file(p) != expect:
                raise ValueError(f"输入哈希不符: {p.name}")

        summaries = [summarize(Path(p)) for p in task["input_files"]]
        payload = {
            "task_id": task["task_id"],
            "attempt_id": task["attempt_id"],
            "generated_at": now(),
            "executor": "mock",
            "summaries": summaries,
            "qty_grand_total": round(sum(s["qty_total"] for s in summaries), 2),
        }
        summary_path = workdir / "summary.json"
        summary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        log_path = workdir / "run.log"
        log_path.write_text(
            "\n".join([f"started_at={started}", f"inputs={len(task['input_files'])}",
                       f"rows_total={sum(s['rows'] for s in summaries)}",
                       f"qty_grand_total={payload['qty_grand_total']}", f"finished_at={now()}"]),
            encoding="utf-8",
        )

        for p in (summary_path, log_path):
            result["outputs"].append(
                {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            )
        print(f"RESULT {task['task_id']} exit=0 outputs={len(result['outputs'])}")
    except Exception as exc:  # noqa: BLE001
        result["exit_code"] = 1
        result["failure_reason"] = str(exc)
        print(f"RESULT {task['task_id']} exit=1 reason={exc}")
        traceback.print_exc(file=sys.stderr)
    finally:
        result["finished_at"] = now()
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
