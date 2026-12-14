"""归位前置：记下目标文件"改前基线"，让复审能核到变更，而不是只看成品。

为什么要它：GULI-GEO-001/A05 被判 REJECT，理由之一是"缺少改前基线或完整变更记录，
无法核实没有动别的东西"。执行器只产出内容，真正落盘的是归位脚本；基线只能在落盘前抓，
落盘后就再也拿不到了。所以基线由归位脚本负责写，写在 evidence/<task>/<attempt>/baseline.json，
同时往账本记一条 baseline 事件——谁改的、改前是什么、改后是什么，一条可核。

用法（在归位脚本里调用）：
    from geo_baseline import capture
    base = capture([OUT], task="GULI-GEO-001", attempt="A06", note="题库归位")
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _fingerprint(path: Path) -> dict:
    if not path.is_file():
        return {"path": str(path), "existed": False}
    raw = path.read_bytes()
    return {
        "path": str(path),
        "existed": True,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "mtime": datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds"),
    }


def capture(paths, task: str, attempt: str, note: str = "", actor: str = "promote", force: bool = False) -> dict:
    """落盘前调用：把目标文件的当前状态记进 attempt 证据，并写账本。

    已有基线就不覆盖：基线只能是最初一版，重复归位时再抓一遍会把"改前"改成"上一次改后"。
    """
    ev = ROOT / "evidence" / task / attempt
    ev.mkdir(parents=True, exist_ok=True)
    out = ev / "baseline.json"
    if out.is_file() and not force:
        old = json.loads(out.read_text(encoding="utf-8"))
        print(f"[BASE] 已有基线，保留不覆盖（{old.get('captured_at')}）")
        return old
    rows = [_fingerprint(Path(p)) for p in paths]
    base = {
        "task_id": task,
        "attempt_id": attempt,
        "captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": note or "归位前基线",
        "targets": rows,
    }
    out = ev / "baseline.json"
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(base, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    # 账本记一条，让 baseline 进入可追溯链；taskctl 不在 sys.path 时静默降级为只写文件。
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import taskctl as T  # noqa: PLC0415

        con = T.connect()
        T.ledger_append(task, attempt, "baseline", actor, {
            "file": str(out),
            "sha256": T.sha256_file(out),
            "targets": rows,
        })
        con.commit()
        con.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] 基线已写文件但未入账本: {exc}")

    for row in rows:
        if row["existed"]:
            print(f"[BASE] {os.path.relpath(row['path'], ROOT)} 改前 {row['bytes']}B {row['sha256'][:12]}…")
        else:
            print(f"[BASE] {os.path.relpath(row['path'], ROOT)} 改前不存在（新建）")
    return base


def record_change(paths, task: str, attempt: str, note: str = "", scope: str = "") -> dict:
    """落盘后调用：补"改后"指纹与声明的作用域，形成一条完整变更记录。"""
    ev = ROOT / "evidence" / task / attempt
    ev.mkdir(parents=True, exist_ok=True)
    base_path = ev / "baseline.json"
    base = {}
    if base_path.is_file():
        base = json.loads(base_path.read_text(encoding="utf-8"))
    before = {row["path"]: row for row in base.get("targets", [])}
    rows = []
    for p in paths:
        now = _fingerprint(Path(p))
        old = before.get(str(p), {"path": str(p), "existed": False})
        rows.append({
            "path": str(p),
            "before": {k: old.get(k) for k in ("existed", "bytes", "sha256")},
            "after": {k: now.get(k) for k in ("existed", "bytes", "sha256")},
            "changed": old.get("sha256") != now.get("sha256"),
        })
    rec = {
        "task_id": task,
        "attempt_id": attempt,
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": note or "归位变更记录",
        "scope": scope or "只写上面列出的目标文件，未改动其他文件",
        "items": rows,
    }
    out = ev / "change_record.json"
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    for row in rows:
        b, a = row["before"], row["after"]
        print(f"[CHANGE] {os.path.relpath(row['path'], ROOT)}: "
              f"{(str(b.get('bytes')) + 'B') if b.get('existed') else '不存在'} → {a.get('bytes')}B "
              f"{'（已变更）' if row['changed'] else '（内容相同）'}")
    return rec


def record_delivery(paths, task: str, attempt: str, actor: str = "promote") -> list:
    """把归位后的正式产物复制一份进 attempt 的 out/，并登记进账本。

    复审只读 attempt 证据目录；正式产物若只落在 data/ 或 sites/，"不在交付指纹表"就成立。
    复制而不是硬链，是为了让证据目录自成一体，事后不被仓库改动影响。
    """
    import shutil  # noqa: PLC0415

    ev = ROOT / "evidence" / task / attempt
    out = ev / "out"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in paths:
        src = Path(p)
        dst = out / src.name
        shutil.copyfile(src, dst)
        rows.append({"file": str(dst), "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
                     "bytes": dst.stat().st_size, "origin": str(src)})
        print(f"[OUT] {os.path.relpath(dst, ROOT)}  {rows[-1]['bytes']}B  {rows[-1]['sha256'][:12]}…")
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import taskctl as T  # noqa: PLC0415

        con = T.connect()
        T.ledger_append(task, attempt, "promoted", actor, {"copies": rows})
        con.commit()
        con.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] 产物已复制但未入账本: {exc}")
    return rows