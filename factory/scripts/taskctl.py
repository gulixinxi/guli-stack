#!/usr/bin/env python3
"""taskctl.py — Guli Task Protocol v0.1 命令行工具。

单一真相源：factory.db（SQLite）。
所有状态迁移、哈希校验、证据落盘都只走这条入口，禁止手工改库。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import difflib
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "factory.db"
EVIDENCE_ROOT = Path(os.environ.get("GULI_EVIDENCE_ROOT", str(ROOT / "evidence")))
PROJECTS_ROOT = ROOT / "docs" / "projects"
BOTS_PATH = ROOT / "docs" / "agents" / "bots.json"
CONTEXT_ROOT = ROOT / "context"
MEMORY_ROOT = ROOT / "docs" / "agents" / "memory"
OWNER_ID = "qingchun"
EXECUTOR_SCRIPTS = {"mock": "mock_executor.py", "deepseek-api": "executor_deepseek.py",
                    "minimax-api": "executor_minimax.py", "codex": "executor_codex.py"}
TASK_ID_RE = re.compile(r"^GULI-[A-Z0-9-]+-[0-9]{3}$")
ATTEMPT_RE = re.compile(r"^A[0-9]{2}$")

# 项目合同（Meta-Kim 闸门1「目标合同」的落盘物）：缺这两节即视为没有合同
CONTRACT_SECTIONS = ("目标", "不做")

STATUSES = [
    "PENDING", "ASSIGNED", "ACCEPTED", "RUNNING", "COMPLETED",
    "VERIFIED", "OWNER_APPROVED", "FAILED", "BLOCKED", "CANCELLED",
]

TRANSITIONS = {
    "PENDING": {"ASSIGNED", "CANCELLED"},
    "ASSIGNED": {"ACCEPTED", "BLOCKED", "FAILED", "CANCELLED"},
    "ACCEPTED": {"RUNNING", "BLOCKED", "FAILED", "CANCELLED"},
    "RUNNING": {"COMPLETED", "FAILED", "BLOCKED", "CANCELLED"},
    "COMPLETED": {"VERIFIED", "FAILED"},
    "VERIFIED": {"OWNER_APPROVED", "FAILED"},
    "OWNER_APPROVED": set(),
    "FAILED": {"ASSIGNED"},
    "BLOCKED": {"ASSIGNED", "CANCELLED"},
    "CANCELLED": set(),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    title TEXT NOT NULL,
    assigned_agent TEXT,
    executor TEXT,
    input_files TEXT NOT NULL,
    input_hashes TEXT NOT NULL,
    allowed_scope TEXT NOT NULL,
    forbidden_scope TEXT NOT NULL,
    acceptance_criteria TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'none',
    attempt_id TEXT NOT NULL,
    checks TEXT NOT NULL DEFAULT '[]',
    depends_on TEXT NOT NULL DEFAULT '[]',
    weight TEXT NOT NULL DEFAULT 'standard',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    owner_agent TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    attempt_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    parent_attempt TEXT,
    executor TEXT,
    status TEXT,
    claimed_identity TEXT,
    observed_identity TEXT,
    started_at TEXT,
    finished_at TEXT,
    exit_code INTEGER,
    output_files TEXT,
    output_hashes TEXT,
    console_log TEXT,
    evidence_dir TEXT,
    failure_reason TEXT,
    PRIMARY KEY (attempt_id, task_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    attempt_id TEXT,
    ts TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT,
    actor TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS approvals (
    task_id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    by TEXT NOT NULL,
    ts TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS approval_requests (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT,
    answered_at TEXT,
    answered_by TEXT
);
CREATE TABLE IF NOT EXISTS handoffs (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent TEXT NOT NULL,
    reason TEXT,
    status TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    closed_at TEXT,
    result TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS works (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    task_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    title TEXT NOT NULL,
    owner_agent TEXT NOT NULL,
    status TEXT NOT NULL,
    result TEXT,
    child_result TEXT,
    opened_at TEXT NOT NULL,
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS goals (
    goal_id TEXT PRIMARY KEY,
    project TEXT NOT NULL,
    name TEXT NOT NULL,
    acceptance TEXT NOT NULL,
    task_ids TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL,
    evidence TEXT,
    note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


# ---------------------------------------------------------------- utilities
def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha256_tree(root: Path) -> str:
    """对目录做可复现的内容哈希：只算工作树，跳过 .git。"""
    root = root.resolve()
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts:
            continue
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        h.update(rel.encode("utf-8") + b"\0")
        h.update(sha256_file(path).encode("ascii") + b"\n")
    return h.hexdigest().upper()


def j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


_OPEN_CONNECTIONS: list[sqlite3.Connection] = []


def connect(db: Path | str | None = None) -> sqlite3.Connection:
    db = Path(db) if db else DEFAULT_DB
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    _OPEN_CONNECTIONS.append(con)
    return con


def close_all() -> None:
    while _OPEN_CONNECTIONS:
        con = _OPEN_CONNECTIONS.pop()
        try:
            con.close()
        except Exception:  # noqa: BLE001
            pass


def init_db(con: sqlite3.Connection) -> None:
    con.executescript(SCHEMA)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS approval_links(
      task_id TEXT PRIMARY KEY, scope TEXT NOT NULL, version INTEGER NOT NULL,
      digest TEXT NOT NULL, input_hashes TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS integrated_claims(
      task_id TEXT NOT NULL, version INTEGER NOT NULL, attempt_id TEXT NOT NULL,
      channel TEXT NOT NULL, state TEXT NOT NULL, claimed_at TEXT NOT NULL,
      receipt_sha256 TEXT,
      PRIMARY KEY(task_id, version));
    CREATE TABLE IF NOT EXISTS prd_versions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      project_id TEXT NOT NULL,
      version INTEGER NOT NULL,
      bundle_hash TEXT NOT NULL,
      docs TEXT NOT NULL,
      status TEXT NOT NULL,
      created_at TEXT NOT NULL,
      created_by TEXT NOT NULL,
      note TEXT NOT NULL DEFAULT '',
      UNIQUE(project_id, version));
    CREATE TABLE IF NOT EXISTS prd_confirms(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      project_id TEXT NOT NULL,
      version INTEGER NOT NULL,
      bundle_hash TEXT NOT NULL,
      confirmed_by TEXT NOT NULL,
      confirmed_at TEXT NOT NULL,
      note TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS units(
      project_id TEXT NOT NULL,
      unit_id TEXT NOT NULL,
      parent TEXT NOT NULL DEFAULT '',
      name TEXT NOT NULL,
      kind TEXT NOT NULL DEFAULT 'module',
      order_no INTEGER NOT NULL DEFAULT 0,
      note TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL,
      PRIMARY KEY(project_id, unit_id));
    CREATE TABLE IF NOT EXISTS task_drafts(
      project_id TEXT NOT NULL,
      task_id TEXT NOT NULL,
      task_type TEXT NOT NULL DEFAULT 'content',
      title TEXT NOT NULL,
      executor TEXT NOT NULL DEFAULT 'dsh-agent',
      agent TEXT NOT NULL DEFAULT '',
      unit_id TEXT NOT NULL DEFAULT '',
      review INTEGER NOT NULL DEFAULT 0,
      criteria TEXT NOT NULL DEFAULT '[]',
      inputs TEXT NOT NULL DEFAULT '[]',
      allow_paths TEXT NOT NULL DEFAULT '[]',
      forbid_paths TEXT NOT NULL DEFAULT '[]',
      note TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      PRIMARY KEY(project_id, task_id));
    """)
    cols = [r[1] for r in con.execute("PRAGMA table_info(tasks)")]
    if "checks" not in cols:  # 旧库迁移：只加列，不动数据
        con.execute("ALTER TABLE tasks ADD COLUMN checks TEXT NOT NULL DEFAULT '[]'")
    for col, ddl in (("review_required", "INTEGER NOT NULL DEFAULT 0"),
                     ("review_verdict", "TEXT"),
                     ("review_by", "TEXT"),
                     ("review_at", "TEXT"),
                     ("depends_on", "TEXT NOT NULL DEFAULT '[]'"),
                     ("prd_version", "INTEGER"),
                     ("prd_hash", "TEXT"),
                     ("unit_id", "TEXT"),
                     ("weight", "TEXT NOT NULL DEFAULT 'standard'")):
        if col not in cols:
            con.execute(f"ALTER TABLE tasks ADD COLUMN {col} {ddl}")
    dcols = [r[1] for r in con.execute("PRAGMA table_info(task_drafts)")]
    if "checks" not in dcols:  # 旧库迁移：草稿也能先记机器校验规则
        con.execute("ALTER TABLE task_drafts ADD COLUMN checks TEXT NOT NULL DEFAULT '[]'")
    con.commit()


def row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    for k in ("input_files", "input_hashes", "allowed_scope", "forbidden_scope",
              "acceptance_criteria", "checks", "depends_on"):
        if d.get(k):
            d[k] = json.loads(d[k])
    return d


def get_task(con: sqlite3.Connection, task_id: str) -> dict:
    row = con.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if row is None:
        raise SystemExit(f"[ERR] 任务不存在: {task_id}")
    return row_to_dict(row)


def get_attempt(con: sqlite3.Connection, task_id: str, attempt_id: str | None = None) -> dict:
    if attempt_id is None:
        row = con.execute(
            "SELECT * FROM attempts WHERE task_id=? ORDER BY attempt_id DESC LIMIT 1", (task_id,)
        ).fetchone()
    else:
        row = con.execute(
            "SELECT * FROM attempts WHERE task_id=? AND attempt_id=?", (task_id, attempt_id)
        ).fetchone()
    if row is None:
        raise SystemExit(f"[ERR] attempt 不存在: {task_id}/{attempt_id}")
    d = dict(row)
    for k in ("claimed_identity", "observed_identity", "output_files", "output_hashes"):
        if d.get(k):
            d[k] = json.loads(d[k])
    return d


def record_event(con, task_id, attempt_id, from_status, to_status, actor, note=""):
    con.execute(
        "INSERT INTO events(task_id,attempt_id,ts,from_status,to_status,actor,note) VALUES(?,?,?,?,?,?,?)",
        (task_id, attempt_id, now(), from_status, to_status, actor_name(actor), note),
    )


def is_light(task: dict) -> bool:
    """轻活单：只有创造和收口，不套复审/审批闸门。"""
    return (task.get("weight") or "standard") == "light"


def set_status(con, task_id: str, new_status: str, actor: str, note: str = "") -> str:
    task = get_task(con, task_id)
    cur = task["execution_status"]
    if new_status not in STATUSES:
        raise SystemExit(f"[ERR] 未知状态: {new_status}")
    if new_status not in TRANSITIONS.get(cur, set()):
        raise SystemExit(f"[ERR] 非法状态迁移: {cur} -> {new_status}（任务 {task_id}）")
    con.execute(
        "UPDATE tasks SET execution_status=?, updated_at=? WHERE task_id=?",
        (new_status, now(), task_id),
    )
    record_event(con, task_id, task["attempt_id"], cur, new_status, actor, note)
    con.commit()
    try:
        ledger_append(task_id, task["attempt_id"], "status", actor,
                      {"from": cur, "to": new_status, "note": note})
    except OSError as exc:
        raise SystemExit(f"[ERR] 账本写入失败，状态已推进但记录没落盘: {exc}")
    try:  # 状态动了，等待自然结束：防止已 PASS 还挂着「在等」
        clear_waiting(con, task_id, "taskctl", f"状态 {cur}->{new_status}")
    except (OSError, SystemExit):
        pass
    return new_status


# ---------------------------------------------------------------- 交接：谁在等谁
# 「等谁」必须入账：depends_on 只管开跑前，管不了「稿子已送出、还在等判定」。
# 等待只记账、不自动催：催由人决定，账本只负责让人看得见等了多久。
HANDOFF_OPEN = "waiting"
HANDOFF_CLOSED = "closed"


def open_handoff(con, task_id: str, to_agent: str, reason: str = "", from_agent: str = "主脑",
                 attempt_id: str | None = None) -> dict:
    task = get_task(con, task_id)
    if task["execution_status"] in TERMINAL:
        raise SystemExit(f"[ERR] 单已终态（{task['execution_status']}），不需要再等: {task_id}")
    existing = current_handoff(con, task_id)
    if existing:
        waited = handoff_minutes(existing)
        raise SystemExit(f"[ERR] 已有未结的等待：等 {existing['to_agent']} 已 {_fmt_age(waited)}；"
                         f"先 handback 再开新的")
    attempt = attempt_id or task["attempt_id"]
    hid = f"HO-{uuid.uuid4().hex[:8]}"
    ts = now()
    con.execute(
        "INSERT INTO handoffs(id,task_id,attempt_id,from_agent,to_agent,reason,status,opened_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (hid, task_id, attempt, from_agent, to_agent, reason, HANDOFF_OPEN, ts),
    )
    con.commit()
    ledger_append(task_id, attempt, "handoff", from_agent,
                  {"handoff_id": hid, "to": to_agent, "reason": reason})
    return {"id": hid, "task_id": task_id, "attempt_id": attempt, "from_agent": from_agent,
            "to_agent": to_agent, "reason": reason, "status": HANDOFF_OPEN, "opened_at": ts}


def current_handoff(con, task_id: str) -> dict | None:
    row = con.execute(
        "SELECT * FROM handoffs WHERE task_id=? AND status=? ORDER BY opened_at DESC LIMIT 1",
        (task_id, HANDOFF_OPEN)).fetchone()
    return dict(row) if row else None


def handoff_minutes(handoff: dict) -> float | None:
    return _age_minutes(handoff.get("opened_at"))


def close_handoff(con, task_id: str, result: str, note: str = "", actor: str = "主脑") -> dict:
    handoff = current_handoff(con, task_id)
    if not handoff:
        raise SystemExit(f"[ERR] 没有未结的等待: {task_id}")
    waited = handoff_minutes(handoff) or 0.0
    ts = now()
    con.execute("UPDATE handoffs SET status=?, closed_at=?, result=?, note=? WHERE id=?",
                (HANDOFF_CLOSED, ts, result, note, handoff["id"]))
    con.commit()
    ledger_append(task_id, handoff["attempt_id"], "handback", actor,
                  {"handoff_id": handoff["id"], "to": handoff["to_agent"], "result": result,
                   "waited_minutes": round(waited, 1), "note": note})
    return {**handoff, "status": HANDOFF_CLOSED, "closed_at": ts, "result": result,
            "note": note, "waited_minutes": round(waited, 1)}


def clear_waiting(con, task_id: str, actor: str = "taskctl", note: str = "") -> None:
    """状态推进后清掉遗留等待：防止「已经 PASS 了还显示在等」。"""
    if current_handoff(con, task_id):
        close_handoff(con, task_id, "auto_closed", note or "状态已推进", actor)


# ---------------------------------------------------------------- 工作树：父/子 work
# 一次请求是一块 work；下面可以挂子 work；子结果回来才向父返回。
# 正在等子结果的岗位不许再接新活：同一 owner_agent 只允许一块未结 work。
WORK_OPEN = "open"
WORK_CLOSED = "closed"
WORK_MAX_DEPTH = 3


def get_work(con, work_id: str) -> dict:
    row = con.execute("SELECT * FROM works WHERE id=?", (work_id,)).fetchone()
    if row is None:
        raise SystemExit(f"[ERR] work 不存在: {work_id}")
    return dict(row)


def work_depth(con, work_id: str | None) -> int:
    depth = 0
    seen: set[str] = set()
    while work_id:
        if work_id in seen:
            raise SystemExit(f"[ERR] work 父子关系成环: {work_id}")
        seen.add(work_id)
        row = con.execute("SELECT parent_id FROM works WHERE id=?", (work_id,)).fetchone()
        if row is None:
            break
        depth += 1
        work_id = row["parent_id"]
    return depth


def open_work(con, task_id: str, owner_agent: str, title: str, parent_id: str | None = None,
              attempt_id: str | None = None) -> dict:
    task = get_task(con, task_id)
    if task["execution_status"] in TERMINAL:
        raise SystemExit(f"[ERR] 单已终态（{task['execution_status']}），不能再开 work: {task_id}")
    if not title.strip():
        raise SystemExit("[ERR] work 必须有一句 title（要做什么，结果长什么样）")
    parent = None
    if parent_id:
        parent = get_work(con, parent_id)
        if parent["status"] != WORK_OPEN:
            raise SystemExit(f"[ERR] 父 work 已结（{parent['status']}），不能再挂子 work: {parent_id}")
        if parent["task_id"] != task_id:
            raise SystemExit("[ERR] 子 work 必须挂在同一张单上（跨单请用 depends_on，不要串 work）")
        if work_depth(con, parent_id) >= WORK_MAX_DEPTH:
            raise SystemExit(f"[ERR] work 层级超过 {WORK_MAX_DEPTH} 层，请拆成新单")
    busy = con.execute(
        "SELECT id,title FROM works WHERE status=? AND owner_agent=? ORDER BY opened_at LIMIT 1",
        (WORK_OPEN, owner_agent)).fetchone()
    if busy:
        raise SystemExit(f"[ERR] {owner_agent} 已有未结 work（{busy['id']}｜{busy['title']}）。"
                         "正在等结果的岗位不许再接新活，先 work close")
    wid = f"WK-{uuid.uuid4().hex[:8]}"
    ts = now()
    attempt = attempt_id or task["attempt_id"]
    con.execute(
        "INSERT INTO works(id,parent_id,task_id,attempt_id,title,owner_agent,status,opened_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (wid, parent_id, task_id, attempt, title, owner_agent, WORK_OPEN, ts),
    )
    con.commit()
    ledger_append(task_id, attempt, "work_open", "orchestrator",
                  {"work_id": wid, "parent_id": parent_id, "owner": owner_agent, "title": title})
    return {"id": wid, "parent_id": parent_id, "task_id": task_id, "attempt_id": attempt,
            "title": title, "owner_agent": owner_agent, "status": WORK_OPEN, "opened_at": ts}


def close_work(con, work_id: str, result: str, note: str = "") -> dict:
    w = get_work(con, work_id)
    if w["status"] != WORK_OPEN:
        raise SystemExit(f"[ERR] work 已结: {work_id}")
    children = con.execute("SELECT id,title FROM works WHERE parent_id=? AND status=? ORDER BY opened_at",
                           (work_id, WORK_OPEN)).fetchall()
    if children:
        names = "、".join(f"{c['id']}｜{c['title']}" for c in children)
        raise SystemExit(f"[ERR] 还有子 work 没结（{names}），父 work 不能先结")
    ts = now()
    con.execute("UPDATE works SET status=?, result=?, closed_at=? WHERE id=?",
                (WORK_CLOSED, result, ts, work_id))
    if w["parent_id"]:
        child = f"{result}｜{note}" if note else result
        parent = get_work(con, w["parent_id"])
        history = (parent.get("child_result") or "").strip()
        combined = (history + "\n" + child).strip() if history else child
        con.execute("UPDATE works SET child_result=? WHERE id=?", (combined, w["parent_id"]))

    con.commit()
    ledger_append(w["task_id"], w["attempt_id"], "work_close", w["owner_agent"],
                  {"work_id": work_id, "result": result, "note": note, "parent_id": w["parent_id"]})
    if w["parent_id"]:
        parent = get_work(con, w["parent_id"])
        ledger_append(parent["task_id"], parent["attempt_id"], "work_child_returned", w["owner_agent"],
                      {"parent_id": w["parent_id"], "child_id": work_id, "result": result})
        print(f"[OK] 子 work {work_id} 已结，结果回给父 {w['parent_id']}（{parent['owner_agent']}）：{child}")
    else:
        print(f"[OK] work {work_id} 已结：{result}" + (f"｜{note}" if note else ""))
    return {**w, "status": WORK_CLOSED, "result": result, "closed_at": ts}


def print_work_tree(con, task_id: str | None = None) -> None:
    rows = con.execute("SELECT * FROM works" + (" WHERE task_id=?" if task_id else "") +
                       " ORDER BY opened_at", (task_id,) if task_id else ()).fetchall()
    by_parent: dict[str | None, list[dict]] = {}
    for row in rows:
        by_parent.setdefault(row["parent_id"], []).append(dict(row))

    def walk(parent_id: str | None, depth: int) -> None:
        for w in by_parent.get(parent_id, []):
            mark = "●" if w["status"] == WORK_OPEN else "○"
            tail = f"｜{w['result']}" if w.get("result") else ""
            child = f"｜子回：{w['child_result']}" if w.get("child_result") else ""
            print(f"{'  ' * depth}{mark} {w['id']}  {w['owner_agent']}  {w['title']}{tail}{child}")
            walk(w["id"], depth + 1)

    if not rows:
        print("（没有 work）")
        return
    walk(None, 0)


# ---------------------------------------------------------------- 上下文管家
# 工厂不保存模型窗口，只保存「给 Bot 的上下文包」。到预算 80% 时落 checkpoint：
# 到停顿点就开新 part + 交接 note；仍在半途就地把事实、锚点、未结项压成一份可续读的包。
CONTEXT_BUDGET_DEFAULT = 12000
CONTEXT_RATIO = 0.8


def estimate_chars(text: str) -> int:
    return len(text)


def context_pack(con, task: dict, at: dict | None, budget: int = CONTEXT_BUDGET_DEFAULT) -> str:
    lines = [
        f"# 任务 {task['task_id']}｜{task['title']}",
        f"状态：{task['execution_status']}｜attempt：{task['attempt_id']}｜执行：{task.get('executor') or '-'}",
        "",
        "## 验收标准（不可改写）",
        *[f"{i}. {c}" for i, c in enumerate(task.get("acceptance_criteria") or [], 1)],
        "",
        "## 机器核验",
    ]
    checks = task.get("checks") or []
    lines += [f"- {json.dumps(c, ensure_ascii=False)}" for c in checks] or ["（无）"]
    lines += ["", "## 边界", f"允许：{task.get('allowed_scope') or '（未写）'}",
              f"禁止：{task.get('forbidden_scope') or '（未写）'}"]
    goals = []
    if task.get("project_id"):
        for g in con.execute("SELECT * FROM goals WHERE project=? ORDER BY goal_id",
                             (task["project_id"],)).fetchall():
            try:
                ids = json.loads(g["task_ids"] or "[]")
            except json.JSONDecodeError:
                ids = []
            if task["task_id"] in ids:
                goals.append(dict(g))
    lines += ["", "## 阶段目标"]
    lines += [f"- {g['goal_id']}｜{g['name']}｜{g['status']}｜验收：{g['acceptance']}"
              for g in goals] or ["（本单未挂阶段目标）"]
    if at:
        lines += ["", "## 本次 attempt", f"状态：{at.get('status')}｜退出码：{at.get('exit_code')}",
                  f"产出：{json.dumps(at.get('output_files') or [], ensure_ascii=False)}"]
    recs = ledger_read(task["task_id"], task["attempt_id"])[-12:]
    lines += ["", "## 最近账本（最近 12 条）"]
    for rec in recs:
        data = json.dumps(rec.get("data") or {}, ensure_ascii=False)
        if len(data) > 240:
            data = data[:240] + "…"
        lines.append(f"- seq {rec['seq']}｜{rec.get('event')}｜{rec.get('actor')}｜{data}")
    hand = current_handoff(con, task["task_id"])
    lines += ["", "## 未结等待", f"{hand['to_agent']}｜{hand.get('reason') or ''}" if hand else "（无）"]
    works = con.execute("SELECT id,owner_agent,title,status,child_result FROM works WHERE task_id=? AND status=?",
                        (task["task_id"], WORK_OPEN)).fetchall()
    lines += ["", "## 未结 work"]
    for w in works:
        tail = f"｜子回：{w['child_result']}" if w["child_result"] else ""
        lines.append(f"- {w['id']}｜{w['owner_agent']}｜{w['title']}{tail}")
    if not works:
        lines.append("（无）")
    text = "\n".join(lines)
    if len(text) > budget * 2:
        text = text[:budget * 2] + "\n…（已截断，完整内容见账本）"
    return text


def context_stopping_point(task: dict, hand: dict | None, open_works: int) -> bool:
    if task["execution_status"] in {"COMPLETED", "VERIFIED", "OWNER_APPROVED", "FAILED",
                                    "BLOCKED", "CANCELLED"}:
        return True
    return hand is None and open_works == 0


def next_action_for(task: dict, at: dict | None) -> str:
    st = task["execution_status"]
    if st == "COMPLETED" and task.get("review_required") and task.get("review_verdict") != "PASS":
        return "送独立复审：taskctl review"
    if st == "COMPLETED":
        return "机器核验：taskctl verify"
    if st == "VERIFIED":
        return "等 Owner 签收：taskctl approve"
    if st in {"FAILED", "BLOCKED"}:
        return "retry 或换通道：taskctl retry"
    if st == "RUNNING":
        return "等回执；到点未回先 handoff 入账"
    return f"推进 {st}：按看板下一步"


def write_context_checkpoint(con, task: dict, text: str, budget: int, ratio: float,
                             mode: str) -> Path:
    at = None
    try:
        at = get_attempt(con, task["task_id"], task["attempt_id"])
    except SystemExit:
        pass
    folder = CONTEXT_ROOT / task["task_id"] / task["attempt_id"]
    folder.mkdir(parents=True, exist_ok=True)
    stamp = now()
    hand = current_handoff(con, task["task_id"])
    open_works = con.execute("SELECT id,owner_agent,title FROM works WHERE task_id=? AND status=? ORDER BY opened_at",
                             (task["task_id"], WORK_OPEN)).fetchall()
    open_items = ([f"等待：{hand['to_agent']}｜{hand.get('reason') or ''}"] if hand else []) + [
        f"work：{w['id']}｜{w['owner_agent']}｜{w['title']}" for w in open_works]
    data = {
        "task_id": task["task_id"], "attempt_id": task["attempt_id"],
        "status": task["execution_status"], "created_at": stamp,
        "budget_chars": budget, "used_chars": len(text), "ratio": round(ratio, 3),
        "mode": mode, "stopping_point": mode == "breakpoint",
        "next_action": next_action_for(task, at),
        "anchors": [f"验收：{c}" for c in (task.get("acceptance_criteria") or [])][:8],
        "open_items": open_items,
        "summary": text[:2000],
    }
    write_json(folder / "checkpoint.json", data)
    md = [f"# 续读包 {task['task_id']} / {task['attempt_id']}", "",
          f"- 时间：{stamp}", f"- 状态：{task['execution_status']}",
          f"- 预算：{len(text)}/{budget} 字符（{ratio:.0%}）", f"- 判定：{mode}", "",
          "## 下一步", data["next_action"], "", "## 上下文包", text]
    (folder / "checkpoint.md").write_text("\n".join(md), encoding="utf-8")
    ledger_append(task["task_id"], task["attempt_id"], "checkpoint", "context-steward",
                  {"mode": mode, "ratio": round(ratio, 3), "path": str(folder / "checkpoint.json")})
    return folder


# ---------------------------------------------------------------- 记忆分层
# team / project / bot 三层，各写各的文件；改前改后进 journal，能追溯是谁把什么改成了什么。
MEMORY_LAYERS = ("team", "project", "bot")


def _safe_agent(name: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "-", name.strip())
    return cleaned.strip("-") or "unknown"


def memory_path(layer: str, project: str | None = None, agent: str | None = None,
                topic: str | None = None) -> Path:
    if layer not in MEMORY_LAYERS:
        raise SystemExit(f"[ERR] 记忆层只能是 {', '.join(MEMORY_LAYERS)}: {layer}")
    if layer == "team":
        base = MEMORY_ROOT / "team"
    elif layer == "project":
        if not project:
            raise SystemExit("[ERR] project 层需要 --project")
        base = MEMORY_ROOT / "project" / _safe_agent(project)
    else:
        if not agent:
            raise SystemExit("[ERR] bot 层需要 --agent")
        base = MEMORY_ROOT / "bot" / _safe_agent(agent)
    base.mkdir(parents=True, exist_ok=True)
    if topic:
        return base / f"{_safe_agent(topic)}.md"
    return base / "MEMORY.md"


def memory_show(layer: str, project: str | None = None, agent: str | None = None,
                topic: str | None = None) -> str:
    p = memory_path(layer, project, agent, topic)
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def memory_add(layer: str, text: str, by: str = "主脑", reason: str = "",
               project: str | None = None, agent: str | None = None,
               topic: str | None = None) -> dict:
    text = text.strip()
    if not text:
        raise SystemExit("[ERR] 记忆内容不能为空")
    p = memory_path(layer, project, agent, topic)
    before = p.read_text(encoding="utf-8") if p.is_file() else ""
    stamp = now()
    bullet = f"- [{stamp}] {text}" + (f"（{by}）" if by else "")
    after = before + ("\n" if before and not before.endswith("\n") else "") + bullet + "\n"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(after, encoding="utf-8")
    touched = [{"path": str(p.relative_to(MEMORY_ROOT)), "before": before, "after": after}]
    if topic:
        base = memory_path(layer, project, agent)
        base_before = base.read_text(encoding="utf-8") if base.is_file() else ""
        link = f"[[{topic}]]"
        if link not in base_before:
            base_after = base_before + ("\n" if base_before else "") + f"- {link}\n"
            base.write_text(base_after, encoding="utf-8")
            touched.append({"path": str(base.relative_to(MEMORY_ROOT)),
                            "before": base_before, "after": base_after})
    journal = MEMORY_ROOT / "journal.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": stamp, "layer": layer, "project": project, "agent": agent,
           "topic": topic, "by": by, "reason": reason,
           "files": [{"path": t["path"], "before_sha": hashlib.sha256(t["before"].encode()).hexdigest().upper(),
                      "after_sha": hashlib.sha256(t["after"].encode()).hexdigest().upper()}
                     for t in touched]}
    with journal.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    return {"path": str(p), "layer": layer, "before": before, "after": after}


# ---------------------------------------------------------------- 阶段目标状态机
# pending → working → reported → done；reported 只是「交了」，不是「过了」。
# done 必须过证据闸：任务单全部 VERIFIED/OWNER_APPROVED，且 Owner 签收。
GOAL_STATUSES = ("pending", "working", "reported", "done", "rework")
GOAL_TRANSITIONS = {
    "pending": {"working"},
    "working": {"reported", "rework"},
    "reported": {"done", "rework"},
    "done": set(),
    "rework": {"working"},
}


def get_goal(con, goal_id: str) -> dict:
    row = con.execute("SELECT * FROM goals WHERE goal_id=?", (goal_id,)).fetchone()
    if row is None:
        raise SystemExit(f"[ERR] goal 不存在: {goal_id}")
    d = dict(row)
    d["task_ids"] = json.loads(d.get("task_ids") or "[]")
    return d


def set_goal_status(con, goal_id: str, new_status: str, note: str = "", evidence: str | None = None) -> dict:
    g = get_goal(con, goal_id)
    if new_status not in GOAL_STATUSES:
        raise SystemExit(f"[ERR] 未知 goal 状态: {new_status}")
    if new_status not in GOAL_TRANSITIONS.get(g["status"], set()):
        raise SystemExit(f"[ERR] 非法 goal 迁移: {g['status']} -> {new_status}")
    con.execute("UPDATE goals SET status=?, note=?, evidence=COALESCE(?, evidence), updated_at=? WHERE goal_id=?",
                (new_status, note, evidence, now(), goal_id))
    con.commit()
    return get_goal(con, goal_id)


def goal_tasks_verified(con, task_ids: list[str]) -> tuple[bool, list[str]]:
    if not task_ids:
        return False, ["（阶段未挂任何任务，不能算 done）"]
    bad = []
    for tid in task_ids:
        st = con.execute("SELECT execution_status FROM tasks WHERE task_id=?", (tid,)).fetchone()
        if st is None or st["execution_status"] not in ("VERIFIED", "OWNER_APPROVED"):
            bad.append(f"{tid}:{st['execution_status'] if st else 'MISSING'}")
    return (not bad, bad)


def sync_goals_from_plan(plan_path: Path, project: str | None = None) -> list[dict]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    project = project or plan.get("project") or ""
    out = []
    for i, st in enumerate(plan.get("stages") or [], 1):
        gid = f"G-{project}-{i:02d}"
        out.append({"goal_id": gid, "project": project, "name": st.get("name"),
                    "acceptance": st.get("acceptance"), "task_ids": st.get("tasks") or [],
                    "status": "pending"})
    return out


def ensure_within(path: Path, allowed: list[Path]) -> None:
    p = path.resolve()
    for base in allowed:
        base = base.resolve()
        try:
            p.relative_to(base)
            return
        except ValueError:
            continue
    raise SystemExit(f"[ERR] 路径越界: {p} 不在允许范围内 {[str(a) for a in allowed]}")


def evidence_dir(task_id: str, attempt_id: str) -> Path:
    return EVIDENCE_ROOT / task_id / attempt_id


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- 账本（append-only）
# 每个 attempt 一本 ledger.jsonl，一行一条记录，只追加不改写；"已投递/已答复"也是新记录。
# 目的是让证据链可审计：谁在什么时候把什么交给了谁，交付物指纹是多少，事后无法抹改。
LEDGER_NAME = "ledger.jsonl"


def ledger_file(task_id: str, attempt_id: str) -> Path:
    return evidence_dir(task_id, attempt_id) / LEDGER_NAME


def ledger_read(task_id: str, attempt_id: str, path: Path | None = None) -> list[dict]:
    """读整本账。半行（崩溃写了半条）直接丢弃，按 seq 升序返回。"""
    path = path or ledger_file(task_id, attempt_id)
    if not path.is_file():
        return []
    records: list[dict] = []
    for row in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not row.strip():
            continue
        try:
            rec = json.loads(row)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and isinstance(rec.get("seq"), int):
            records.append(rec)
    records.sort(key=lambda r: r["seq"])
    return records


def actor_name(actor: str) -> str:
    """谁动的这条记录：命令行默认 orchestrator，面板/脚本可用 GULI_ACTOR 顶掉。

    只覆盖 orchestrator 这个笼统默认值，显式写了 actor（如 qingchun、taskctl）的不动。
    """
    if actor == "orchestrator":
        env = (os.environ.get("GULI_ACTOR") or "").strip()
        if env:
            return env
    return actor


def ledger_append(task_id: str, attempt_id: str, event: str, actor: str, data: dict | None = None,
                  path: Path | None = None) -> dict:
    """追加一条记录并 fsync 落盘后才返回（写完才算数）。"""
    actor = actor_name(actor)
    path = path or ledger_file(task_id, attempt_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = ledger_read(task_id, attempt_id, path)
    record: dict = {"seq": (existing[-1]["seq"] if existing else 0) + 1, "ts": now(),
                    "event": event, "actor": actor}
    if data:
        record["data"] = data
    torn = path.is_file() and path.stat().st_size > 0 and path.read_bytes()[-1:] != b"\n"
    line = ("\n" if torn else "") + json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())
    return record


def ledger_problems(task_id: str, attempt_id: str) -> list[str]:
    return ledger_file_problems(ledger_file(task_id, attempt_id))


def ledger_file_problems(path: Path) -> list[str]:
    """账本完整性：行可解析、seq 从 1 连续、末行写完整、不是空账。"""
    if not path.is_file():
        return [f"账本缺失 {path.name}（本 attempt 没有做过任何登记）"]
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return ["账本是空文件"]
    problems: list[str] = []
    seqs: list[int] = []
    for i, row in enumerate([r for r in text.split("\n") if r.strip()], 1):
        try:
            rec = json.loads(row)
        except json.JSONDecodeError:
            problems.append(f"账本第 {i} 行不是完整 JSON（半行）")
            continue
        if not isinstance(rec.get("seq"), int):
            problems.append(f"账本第 {i} 行缺 seq")
            continue
        if not rec.get("event"):
            problems.append(f"账本第 {i} 行缺 event")
        seqs.append(rec["seq"])
    if seqs and seqs != list(range(1, len(seqs) + 1)):
        problems.append("账本 seq 不连续（有记录被删或漏写）")
    if not text.endswith("\n"):
        problems.append("账本末行未写完整（缺换行）")
    return problems


def deliverables_fingerprint(output_files: list[str]) -> list[dict]:
    """交付物指纹：路径、字节、sha256。复审以它为准，不看截断副本。"""
    prints: list[dict] = []
    for raw in output_files or []:
        p = Path(raw)
        if not p.is_file():
            prints.append({"path": str(p), "missing": True})
            continue
        stat = p.stat()
        prints.append({"path": str(p), "name": p.name, "bytes": stat.st_size,
                       "sha256": sha256_file(p), "mtime": datetime.fromtimestamp(
                           stat.st_mtime).astimezone().isoformat(timespec="seconds")})
    return prints


def fingerprint_block(prints: list[dict]) -> str:
    rows = ["| 文件 | 字节 | sha256 | 本地路径 |", "|---|---|---|---|"]
    for f in prints:
        if f.get("missing"):
            rows.append(f"| 缺失 | - | - | {f['path']} |")
            continue
        rows.append(f"| {f['name']} | {f['bytes']} | {f['sha256']} | {f['path']} |")
    return "\n".join(rows)


def ledger_seed_if_missing(task_id: str, attempt_id: str, at: dict, path: Path | None = None) -> bool:
    """账本上线前就存在的 attempt：按现有证据补一条 imported，不冒充当时的顺序。"""
    target = path or ledger_file(task_id, attempt_id)
    if target.is_file() and target.stat().st_size > 0:
        return False
    ledger_append(task_id, attempt_id, "imported", "taskctl", {
        "note": "账本上线前已有的 attempt，按现有证据补登；本记录不代表当时的真实顺序",
        "attempt_status": at.get("status"), "exit_code": at.get("exit_code"),
        "files": deliverables_fingerprint(at.get("output_files") or []),
    }, path=target)
    return True


CONTRACT_TEMPLATE = """# 项目合同：{project}

> 本文件是 Meta-Kim 闸门1「目标合同」的落盘物。没有这份合同，不允许建单。

## 目标

（这个项目要交付什么，一句话说清；再说清给谁用、什么时候算完成。）

## 成功判定

- （可观察的标准，例如：门店能在后台看到提醒记录）

## 不做

- （明确排除的范围；越界即视为超出合同，需回本闸门重签）

## 边界与风险

- 前置依赖：
- 外部账号/资质：
- 涉及数据与权限：

## 人工介入（HITL）

- 触线条件：（例如改生产库、发文、付款、对外授权）

## 负责人

- Owner：{owner}
"""


def contract_path(project_id: str) -> Path:
    return PROJECTS_ROOT / project_id / "CONTRACT.md"


def _contract_section(text: str, name: str) -> str | None:
    m = re.search(rf"^#+\s*{name}\s*$", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^#+\s", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def _real_content(section: str) -> str:
    """去掉模板占位行（以「（」开头）与空行，剩下的才算真内容。"""
    keep = [ln.strip() for ln in section.splitlines()
            if ln.strip() and not ln.strip().startswith("（")]
    return "\n".join(keep)


def contract_problems(project_id: str) -> list[str]:
    p = contract_path(project_id)
    if not p.is_file():
        return [f"项目合同不存在: {p}（先跑 taskctl contract --project {project_id}）"]
    text = p.read_text(encoding="utf-8", errors="replace")
    problems = []
    for sec, minlen in (("目标", 15), ("不做", 4)):
        body = _contract_section(text, sec)
        if body is None:
            problems.append(f"项目合同缺「{sec}」小节: {p}")
            continue
        real = _real_content(body)
        if len(real) < minlen:
            problems.append(f"项目合同「{sec}」只有模板占位，没有实际内容: {p}")
    return problems


def cmd_contract(args) -> int:
    p = contract_path(args.project)
    if p.is_file() and not args.force:
        print(f"[OK] 合同已存在（未改动）: {p}")
        return 0
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(CONTRACT_TEMPLATE.format(project=args.project, owner=OWNER_ID), encoding="utf-8")
    print(f"[OK] 合同模板已生成，待填: {p}")
    return 0


# ---------------------------------------------------------------- PRD 收件口
# 需求在外部（豆包/GPT/千问）聊，成品按这 8 节写成文件进厂；工厂只校验结构、起草合同。
PRD_TEMPLATE = """# PRD：{project}

## 目标

（一句话说清这个项目要解决什么问题、给谁解决。）

## 受众

（谁用：老板、店长、顾客、平台访客？他们的场景是什么。）

## 交付清单

- （页面或功能，逐条列，每条可单独验收）

## 语言与地区

（中文 / 中英双语；面向哪个地区，是否涉及备案。）

## 不做

- （明确排除：不做支付、不做后台、不做会员体系……）

## 验收标准

- （可观察的结果：能打开、表单能收到、手机宽度不乱、加载几秒内）

## 素材与联系方式

（公司名、地址、电话、微信、图片素材从哪来，谁提供。）

## 上线与维护

（域名、服务器、备案、谁更新内容、多久一次。）
"""

PRD_SECTIONS = [
    ("目标", ("目标", "目的", "背景"), 12),
    ("受众", ("受众", "用户", "面向"), 4),
    ("交付清单", ("交付", "页面", "功能", "范围"), 10),
    ("语言与地区", ("语言", "地区", "多语言"), 2),
    ("不做", ("不做", "非目标", "排除"), 6),
    ("验收标准", ("验收", "成功判定", "标准"), 8),
    ("素材与联系方式", ("素材", "联系方式", "资料", "品牌"), 3),
    ("上线与维护", ("上线", "维护", "部署", "运营"), 3),
]


def _prd_section(text: str, aliases: tuple[str, ...]) -> str | None:
    """按标题关键词找小节，容忍「## 一、目标」这类写法。"""
    for m in re.finditer(r"^#+\s*(.+)$", text, re.M):
        title = m.group(1).strip()
        if any(a in title for a in aliases):
            start = m.end()
            nxt = re.search(r"^#+\s", text[start:], re.M)
            body = text[start:start + nxt.start()] if nxt else text[start:]
            return body
    return None


def prd_problems(text: str) -> list[str]:
    problems = []
    for name, aliases, minlen in PRD_SECTIONS:
        body = _prd_section(text, aliases)
        if body is None:
            problems.append(f"缺小节：{name}（标题里带这几个字之一即可：{'/'.join(aliases)}）")
            continue
        real = re.sub(r"[（(][^）)]*[）)]", "", body)  # 去掉占位括号
        real = "\n".join(ln.strip() for ln in real.splitlines() if ln.strip())
        if len(real) < minlen:
            problems.append(f"小节「{name}」内容太短（{len(real)} 字，至少 {minlen} 字）")
    return problems


def _draft_contract_from_prd(project: str, text: str) -> str:
    goal = _real_content(_prd_section(text, ("目标", "目的", "背景")) or "")
    won = _real_content(_prd_section(text, ("不做", "非目标", "排除")) or "")
    acc = _real_content(_prd_section(text, ("验收", "成功判定", "标准")) or "")
    lang = _real_content(_prd_section(text, ("语言", "地区", "多语言")) or "")
    deliver = _real_content(_prd_section(text, ("交付", "页面", "功能", "范围")) or "")
    return f"""# 项目合同：{project}

> 本文件由 PRD 自动起草（{now()}），Owner 必须逐条确认后才算生效。
> 来源：`docs/projects/{project}/PRD.md`

## 目标

{goal or "（PRD 目标段为空，需 Owner 补）"}

## 成功判定

{acc or "（PRD 验收段为空，需 Owner 补）"}

## 不做

{won or "（PRD 未写不做的事，需 Owner 补）"}

## 边界与风险

- 语言与地区：{lang or "未定"}
- 交付清单：
{deliver or "- 未定"}

## 人工介入（HITL）

- 触线条件：对外发布上线、对外授权、涉及付款或生产数据

## 负责人

- Owner：{OWNER_ID}
"""


# ---------------------------------------------------------------- 队伍卡
TEAMS_ROOT = ROOT / "docs" / "teams"
TEAM_ROLES = ("队长", "执行", "审查")


def team_path(project_id: str) -> Path:
    return TEAMS_ROOT / f"{project_id}.md"


def team_problems(path: Path) -> list[str]:
    """按手册第零节的约定校验队伍卡：位置齐、执行与审查不同模型。"""
    if not path.is_file():
        return [f"队伍卡不存在: {path}（复制 docs/teams/_TEMPLATE.md 后填写）"]
    rows: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and cells[0] in TEAM_ROLES:
            rows[cells[0]] = cells

    problems: list[str] = []
    for role in TEAM_ROLES:
        if role not in rows:
            problems.append(f"缺「{role}」一行（表格首列必须正好是这两个字）")
    for role, cells in rows.items():
        if len(cells) < 3 or not cells[1] or not cells[2]:
            problems.append(f"「{role}」的名称或模型为空")
    if "执行" in rows and "审查" in rows and len(rows["执行"]) >= 3 and len(rows["审查"]) >= 3:
        def _split(cell: str) -> tuple[str, str]:
            parts = [x.strip().lower() for x in cell.split("/", 1)]
            return (parts[0], parts[1]) if len(parts) == 2 else (parts[0], "")

        ep, em = _split(rows["执行"][2])
        rp, rm = _split(rows["审查"][2])
        if ep and rp and (ep == rp or (em and rm and em == rm)):
            problems.append(f"执行与审查用同一个模型（{rows['执行'][2]} vs {rows['审查'][2]}），违反写审分离")
    return problems


def cmd_team(args) -> int:
    """校验队伍卡是否符合小队制约定；--init 按模板生成一份。"""
    src = TEAMS_ROOT / "_TEMPLATE.md"
    if args.template:
        out = Path(args.out) if args.out else src
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.resolve() == src.resolve() and src.is_file():
            print(f"[OK] 模板就在这: {out}")
            return 0
        out.write_text(src.read_text(encoding="utf-8") if src.is_file() else "# 队伍卡\n",
                       encoding="utf-8")
        print(f"[OK] 队伍卡模板: {out}")
        return 0
    if not args.project:
        raise SystemExit("[ERR] 需要 --project")
    p = team_path(args.project)
    if args.init:
        if p.is_file() and not args.force:
            print(f"[OK] 队伍卡已存在，未改动: {p}")
            return 0
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src.read_text(encoding="utf-8") if src.is_file() else "# 队伍卡\n",
                     encoding="utf-8")
        print(f"[OK] 已按模板生成，待填: {p}")
        return 0
    probs = team_problems(p)
    if probs:
        print(f"[FAIL] 队伍卡不合规: {p}")
        for x in probs:
            print(f"  - {x}")
        return 1
    print(f"[OK] 队伍卡合规: {p}")
    return 0


def cmd_prd(args) -> int:
    """PRD 收件口：外部聊好的需求按模板进厂，校验结构并起草合同。"""
    if args.template:
        out = Path(args.out) if args.out else ROOT / "docs" / "PRD_TEMPLATE.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(PRD_TEMPLATE.format(project="<项目名>"), encoding="utf-8")
        print(f"[OK] PRD 模板已写入: {out}")
        return 0

    if not args.file and not args.text:
        raise SystemExit("[ERR] 需要 --file <prd.md> 或 --text <正文>（或用 --template 生成模板）")
    if not args.project:
        raise SystemExit("[ERR] 需要 --project <项目编号>，如 GULI-TAX")

    if args.file:
        src = Path(args.file).resolve()
        if not src.is_file():
            raise SystemExit(f"[ERR] PRD 文件不存在: {src}")
        text = src.read_text(encoding="utf-8", errors="replace")
        origin = str(src)
    else:
        text = args.text
        origin = "inline-text"

    dest = PROJECTS_ROOT / args.project / "PRD.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")

    problems = prd_problems(text)
    print(f"[INFO] PRD 已收: {dest}（来源 {origin}）")
    for name, _, _ in PRD_SECTIONS:
        mark = "OK " if not any(p.startswith(f"缺小节：{name}") or p.startswith(f"小节「{name}」")
                                for p in problems) else "缺 "
        print(f"  [{mark}] {name}")
    if problems:
        print("[FAIL] PRD 不合格，逐条补：")
        for p in problems:
            print(f"  - {p}")
        print(f"[HINT] 补齐后重跑：taskctl prd --project {args.project} --file {dest}")
        return 1

    cp = contract_path(args.project)
    if cp.is_file():
        print(f"[OK] 合同已存在，未改动: {cp}（如需按 PRD 重起草，删掉后重跑本命令）")
    else:
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(_draft_contract_from_prd(args.project, text), encoding="utf-8")
        print(f"[OK] 合同草案已起草，待 Owner 确认: {cp}")
    print(f"[NEXT] 确认合同 → taskctl create --task-id GULI-{args.project}-001 --project {args.project} ...")
    return 0


# ---------------------------------------------------------------- PRD 版本与确认
# 需求层的最小闭环：冻结一版（算 bundle 哈希）→ Owner 确认（记人/时间/哈希）→ 建单挂版本。
# 文档一改，哈希就变，确认作废，必须出新版——这就是「变更有记录」。
PRD_DOC_NAMES = ("PRD.md", "CONTRACT.md", "BRIEF.md")


def _prd_rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p.resolve())


def prd_doc_paths(project: str, extra: list[str] | None = None) -> list[Path]:
    if extra:
        paths = [Path(p).resolve() for p in extra]
        for p in paths:
            if not p.is_file():
                raise SystemExit(f"[ERR] 文档不存在: {p}")
        return sorted(set(paths))

    d = PROJECTS_ROOT / project
    # 有正式 PRD.md 就只收它：BRIEF 是历史输入，不该混进同一版哈希
    if (d / "PRD.md").is_file():
        return [d / "PRD.md"]
    paths = [d / n for n in PRD_DOC_NAMES if (d / n).is_file()]
    if not paths and d.is_dir():
        paths = [p for p in sorted(d.glob("*.md"))
                 if re.search(r"PRD|BRIEF|CONTRACT", p.name, re.I)]
    if not paths:
        raise SystemExit(
            f"[ERR] {project} 目录下没有 PRD/合同文档；先收 PRD：\n"
            f"  taskctl prd --project {project} --file <prd.md>")
    return paths


def prd_bundle(docs: list[Path]) -> tuple[list[dict], str]:
    rows = [{"path": _prd_rel(p), "sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in docs]
    rows.sort(key=lambda r: r["path"])
    h = hashlib.sha256()
    for r in rows:
        h.update(r["path"].encode("utf-8") + b"\0")
        h.update(r["sha256"].encode("ascii") + b"\n")
    return rows, h.hexdigest().upper()


def prd_latest(con: sqlite3.Connection, project: str, status: str | None = None) -> dict | None:
    sql = "SELECT * FROM prd_versions WHERE project_id=?"
    params: list = [project]
    if status:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY version DESC LIMIT 1"
    row = con.execute(sql, params).fetchone()
    return dict(row) if row else None


def prd_confirmed(con: sqlite3.Connection, project: str) -> dict | None:
    return prd_latest(con, project, "confirmed")


def prd_confirm_row(con: sqlite3.Connection, project: str, version: int) -> dict | None:
    row = con.execute(
        "SELECT * FROM prd_confirms WHERE project_id=? AND version=? "
        "ORDER BY id DESC LIMIT 1", (project, version)).fetchone()
    return dict(row) if row else None


def prd_drift(ver: dict) -> list[str]:
    """已冻结的文档有没有被改过：逐份复核落库时的 sha256。"""
    bad = []
    for d in json.loads(ver["docs"]):
        p = Path(d["path"])
        if not p.is_absolute():
            p = ROOT / d["path"]
        if not p.is_file():
            bad.append(f"缺失 {d['path']}")
        elif sha256_file(p) != d["sha256"]:
            bad.append(f"已改 {d['path']}")
    return bad


def cmd_prd_freeze(args) -> int:
    """把当前文档冻结成一个 PRD 版本，算出整包 bundle_hash。"""
    con = connect(args.db)
    init_db(con)
    docs = prd_doc_paths(args.project, args.doc)
    rows, bundle = prd_bundle(docs)
    latest = prd_latest(con, args.project)

    if latest and latest["bundle_hash"] == bundle:
        print(f"[OK] 内容没变，当前就是 v{latest['version']}（{latest['status']}）"
              f" bundle={bundle[:12]}")
        return 0

    if latest and latest["status"] == "confirmed" and not args.change:
        raise SystemExit(
            f"[ERR] v{latest['version']} 已确认，但文档已改动。改需求必须写明原因：\n"
            f"  taskctl prd-freeze --project {args.project} --change \"为什么改\"")

    version = (latest["version"] + 1) if latest else 1
    con.execute("UPDATE prd_versions SET status='superseded' WHERE project_id=? AND status!='superseded'",
                (args.project,))
    con.execute(
        "INSERT INTO prd_versions(project_id,version,bundle_hash,docs,status,created_at,"
        "created_by,note) VALUES(?,?,?,?,?,?,?,?)",
        (args.project, version, bundle, j(rows), "frozen", now(),
         getattr(args, "by", None) or OWNER_ID, args.change or args.note or ""))
    con.commit()
    print(f"[OK] 已冻结 {args.project} v{version} bundle={bundle[:12]} 文档 {len(rows)} 份")
    for r in rows:
        print(f"  - {r['path']}  {r['sha256'][:12]}  {r['bytes']}B")
    if args.change:
        print(f"[CHANGE] 相对 v{version - 1} 的变更理由：{args.change}")
    print(f"[NEXT] Owner 确认：taskctl prd-confirm --project {args.project} --version {version}")
    return 0


def cmd_prd_confirm(args) -> int:
    """Owner 确认某一版：核对磁盘哈希仍等于冻结值，然后记人、记时间、记哈希。"""
    con = connect(args.db)
    init_db(con)
    if args.version:
        row = con.execute("SELECT * FROM prd_versions WHERE project_id=? AND version=?",
                          (args.project, args.version)).fetchone()
        ver = dict(row) if row else None
        if not ver:
            raise SystemExit(f"[ERR] {args.project} 没有 v{args.version}")
    else:
        ver = prd_latest(con, args.project)
        if not ver:
            raise SystemExit(f"[ERR] {args.project} 还没冻结过 PRD，先 prd-freeze")

    if ver["status"] == "confirmed":
        c = prd_confirm_row(con, args.project, ver["version"]) or {}
        print(f"[OK] v{ver['version']} 已于 {c.get('confirmed_at', '?')} 由 "
              f"{c.get('confirmed_by', '?')} 确认，无需重复")
        return 0
    if ver["status"] == "superseded":
        raise SystemExit(f"[ERR] v{ver['version']} 已被新版取代，确认最新版："
                         f"taskctl prd-status --project {args.project}")

    drift = prd_drift(ver)
    if drift:
        raise SystemExit("[ERR] 文档在冻结后被改过，确认的不是这一版：\n"
                         + "\n".join(f"  - {x}" for x in drift)
                         + f"\n[HINT] 重新冻结：taskctl prd-freeze --project {args.project}")

    by = getattr(args, "by", None) or OWNER_ID
    con.execute(
        "INSERT INTO prd_confirms(project_id,version,bundle_hash,confirmed_by,"
        "confirmed_at,note) VALUES(?,?,?,?,?,?)",
        (args.project, ver["version"], ver["bundle_hash"], by, now(), args.note or ""))
    con.execute("UPDATE prd_versions SET status='confirmed' WHERE project_id=? AND version=?",
                (args.project, ver["version"]))
    con.commit()
    print(f"[OK] 需求已确认 {args.project} v{ver['version']} bundle={ver['bundle_hash'][:12]} "
          f"由 {by} 于 {now()}")
    print(f"[NEXT] 建单会自动挂上这个版本：taskctl create --project {args.project} ...")
    return 0


def _prd_line(ver: dict, con: sqlite3.Connection) -> str:
    c = prd_confirm_row(con, ver["project_id"], ver["version"])
    tail = f" 确认人={c['confirmed_by']} 时间={c['confirmed_at'][:16]}" if c else ""
    return (f"  v{ver['version']:<3} {ver['status']:<10} {ver['bundle_hash'][:12]}  "
            f"{ver['created_at'][:16]}{tail}")


def cmd_prd_status(args) -> int:
    con = connect(args.db)
    init_db(con)
    if args.all:
        ids = [r["project_id"] for r in con.execute(
            "SELECT DISTINCT project_id FROM prd_versions ORDER BY project_id")]
        if not ids:
            print("[INFO] 还没有任何 PRD 版本，先 prd-freeze")
            return 0
        for pid in ids:
            ver = prd_latest(con, pid)
            mark = "已确认" if ver["status"] == "confirmed" else ver["status"]
            print(f"{pid:<16} v{ver['version']} {mark} bundle={ver['bundle_hash'][:12]}")
        return 0
    if not args.project:
        raise SystemExit("[ERR] 需要 --project，或 --all 看全部")
    rows = con.execute("SELECT * FROM prd_versions WHERE project_id=? ORDER BY version DESC",
                       (args.project,)).fetchall()
    if not rows:
        print(f"[INFO] {args.project} 还没冻结过 PRD（画布第 3 段会一直显示待确认）")
        return 0
    print(f"[INFO] {args.project} 的 PRD 版本（新的在上）：")
    for r in rows:
        ver = dict(r)
        print(_prd_line(ver, con))
        if ver["note"]:
            print(f"       变更：{ver['note']}")
        drift = prd_drift(ver)
        if drift:
            print(f"       [漂移] {', '.join(drift)}")
    return 0


def cmd_prd_verify(args) -> int:
    """复核：已确认版本对应的文档是否还是当初那份。"""
    con = connect(args.db)
    init_db(con)
    if not args.project:
        raise SystemExit("[ERR] 需要 --project")
    ver = prd_latest(con, args.project, "confirmed")
    if not ver:
        print(f"[INFO] {args.project} 没有已确认的 PRD 版本")
        return 0
    drift = prd_drift(ver)
    if drift:
        print(f"[FAIL] v{ver['version']} 确认后文档被改：")
        for x in drift:
            print(f"  - {x}")
        print(f"[HINT] 出新版：taskctl prd-freeze --project {args.project} --change \"...\"")
        return 1
    print(f"[OK] v{ver['version']} 文档与确认时一致 bundle={ver['bundle_hash'][:12]}")
    return 0


# ---------------------------------------------------------------- 功能单元
# 画布上的一个节点 = 一个功能单元。工单挂在单元下，单元状态由工单推出来，不手填。
UNIT_DONE = ("VERIFIED", "OWNER_APPROVED", "CANCELLED")


def unit_tasks(con: sqlite3.Connection, project: str, unit_id: str) -> list[dict]:
    rows = con.execute(
        "SELECT task_id,execution_status,executor,title FROM tasks "
        "WHERE project_id=? AND unit_id=? ORDER BY task_id", (project, unit_id)).fetchall()
    return [dict(r) for r in rows]


def unit_state(tasks: list[dict]) -> str:
    if not tasks:
        return "未开始"
    st = [t["execution_status"] for t in tasks]
    if any(s in ("RUNNING", "COMPLETED", "ASSIGNED", "ACCEPTED") for s in st):
        return "进行中"
    if any(s == "FAILED" for s in st):
        return "有问题"
    if all(s in UNIT_DONE for s in st):
        return "已完成"
    return "待开跑"


def list_units(con: sqlite3.Connection, project: str) -> list[dict]:
    rows = con.execute(
        "SELECT * FROM units WHERE project_id=? ORDER BY order_no, unit_id", (project,)).fetchall()
    out = []
    for r in rows:
        u = dict(r)
        u["tasks"] = unit_tasks(con, project, u["unit_id"])
        u["state"] = unit_state(u["tasks"])
        out.append(u)
    return out


def cmd_unit(args) -> int:
    """功能单元台账：给节点编号、挂工单、看每格进度。"""
    con = connect(args.db)
    init_db(con)
    if not args.project:
        raise SystemExit("[ERR] 需要 --project")

    if args.add:
        if not args.name:
            raise SystemExit("[ERR] --add 需要同时给 --name")
        old = con.execute("SELECT 1 FROM units WHERE project_id=? AND unit_id=?",
                          (args.project, args.add)).fetchone()
        if old and not args.force:
            raise SystemExit(f"[ERR] 单元已存在: {args.add}（改它用 --force）")
        if args.parent and not con.execute(
                "SELECT 1 FROM units WHERE project_id=? AND unit_id=?",
                (args.project, args.parent)).fetchone() and args.parent != args.add[:2]:
            print(f"[WARN] 父单元 {args.parent} 还没建，先建父级更清楚")
        con.execute(
            "INSERT INTO units(project_id,unit_id,parent,name,kind,order_no,note,created_at) "
            "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(project_id,unit_id) DO UPDATE SET "
            "parent=excluded.parent,name=excluded.name,kind=excluded.kind,"
            "order_no=excluded.order_no,note=excluded.note",
            (args.project, args.add, args.parent or "", args.name, args.kind,
             args.order or 0, args.note or "", now()))
        con.commit()
        print(f"[OK] 单元 {args.project}/{args.add} {args.name}"
              f"{' 父=' + args.parent if args.parent else ''}")
        return 0

    if args.bind:
        if not con.execute("SELECT 1 FROM units WHERE project_id=? AND unit_id=?",
                           (args.project, args.bind)).fetchone():
            raise SystemExit(f"[ERR] 单元不存在: {args.bind}")
        ids = args.task or []
        if not ids:
            raise SystemExit("[ERR] --bind 需要 --task 给工单号")
        for tid in ids:
            row = con.execute("SELECT project_id FROM tasks WHERE task_id=?", (tid,)).fetchone()
            if not row:
                raise SystemExit(f"[ERR] 工单不存在: {tid}")
            if row["project_id"] != args.project:
                raise SystemExit(f"[ERR] {tid} 属于 {row['project_id']}，不是 {args.project}")
        con.executemany("UPDATE tasks SET unit_id=? WHERE task_id=?",
                        [(args.bind, tid) for tid in ids])
        con.commit()
        print(f"[OK] {len(ids)} 单挂到 {args.project}/{args.bind}")
        return 0

    if args.rm:
        n = con.execute("SELECT count(*) FROM tasks WHERE project_id=? AND unit_id=?",
                        (args.project, args.rm)).fetchone()[0]
        if n and not args.force:
            raise SystemExit(f"[ERR] {args.rm} 下还挂着 {n} 单，不能删")
        con.execute("DELETE FROM units WHERE project_id=? AND unit_id=?", (args.project, args.rm))
        con.commit()
        print(f"[OK] 已删单元 {args.rm}")
        return 0

    if args.draft:
        doc = prd_doc_paths(args.project, args.doc)[0]
        text = doc.read_text(encoding="utf-8", errors="replace")
        drafts = _draft_units(text)
        if not drafts:
            print("[INFO] 没从文档标题里找到可编号的小节")
            return 0
        print(f"[INFO] 从 {_prd_rel(doc)} 起草 {len(drafts)} 个单元"
              f"（只打印，加 --write 才落库）")
        for no, name in drafts:
            print(f'  taskctl unit --project {args.project} --add {no} --name "{name}"')
        if args.write:
            for no, name in drafts:
                con.execute(
                    "INSERT INTO units(project_id,unit_id,parent,name,kind,order_no,note,created_at)"
                    " VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(project_id,unit_id) DO NOTHING",
                    (args.project, no, no[:-1] if len(no) > 2 else "", name, "module",
                     int(re.sub(r"\D", "", no) or 0), "drafted", now()))
            con.commit()
            print(f"[OK] 已写入 {len(drafts)} 个单元（编号可再改）")
        return 0

    units = list_units(con, args.project)
    if not units:
        print(f"[INFO] {args.project} 还没有功能单元；先从文档起草：\n"
              f"  taskctl unit --project {args.project} --draft")
        return 0
    done = sum(1 for u in units if u["state"] == "已完成")
    doing = sum(1 for u in units if u["state"] == "进行中")
    todo = sum(1 for u in units if u["state"] == "未开始")
    print(f"[INFO] {args.project} 功能单元 {len(units)} 个 · 已完成 {done} · "
          f"进行中 {doing} · 未开始 {todo}")
    for u in units:
        n = len(u["tasks"])
        bound = ",".join(t["task_id"] for t in u["tasks"]) if n else "无单"
        print(f"  {u['unit_id']:<5} {u['state']:<5} {u['name']:<20} {n} 单  {bound}")
    return 0


def _draft_units(text: str) -> list[tuple[str, str]]:
    """只从「交付/功能/页面/范围/模块」这类小节里的清单起草单元。

    不拿整篇标题当单元：文档章节是写作结构，功能单元是交付结构，两者不是一回事。
    """
    body = None
    for alias in (("交付", "页面", "功能", "范围", "模块"),
                  ("任务卡", "阶段任务", "拆单")):
        sec = _prd_section(text, alias)
        if sec and _real_content(sec):
            body = sec
            break
    if body is None:
        return []
    items: list[str] = []
    for line in body.splitlines():
        s = line.strip()
        m = re.match(r"^(?:[-*+]|\d+[.、)]|\|)\s*(.+)$", s)
        if not m:
            continue
        name = m.group(1).split("|")[0].strip(" *`")
        name = re.sub(r"[*`]", "", name)
        if len(name) < 2 or name.startswith("---"):
            continue
        short = re.split(r"[：:，,。；;（(]", name)[0].strip()
        items.append((short or name)[:24])
    out = []
    for i, name in enumerate(items[:40], 1):
        out.append((f"{i:02d}", name))
    return out


# ---------------------------------------------------------------- commands
def cmd_draft(args) -> int:
    """拆单草稿：验收标准没写齐，只能存草稿；草稿不是工单，谁也派不出去、跑不起来。

    草稿只是把「想拆什么单」先记下来，省得在脑子里攒着。
    真正的门禁还在 create 那一侧：promote 才落 tasks 表，criteria 空的一律驳回。
    """
    con = connect(args.db)
    init_db(con)

    if args.rm:
        if not args.task_id:
            raise SystemExit("[ERR] --rm 需要 --task-id")
        n = con.execute("DELETE FROM task_drafts WHERE project_id=? AND task_id=?",
                        (args.project, args.task_id)).rowcount
        con.commit()
        print(f"[OK] 删掉草稿 {args.task_id}" if n else f"[INFO] 没有这个草稿：{args.task_id}")
        return 0

    if args.promote:
        if not args.task_id:
            raise SystemExit("[ERR] --promote 需要 --task-id")
        row = con.execute("SELECT * FROM task_drafts WHERE project_id=? AND task_id=?",
                          (args.project, args.task_id)).fetchone()
        if not row:
            raise SystemExit(f"[ERR] 没有草稿 {args.task_id}")
        d = dict(row)
        criteria = [c for c in json.loads(d["criteria"] or "[]") if c.strip()]
        if not criteria:
            raise SystemExit(
                f"[ERR] {d['task_id']} 的验收标准还是空的——草稿不许 promote，也不许开跑\n"
                f"  先补：taskctl draft --project {args.project} --task-id {d['task_id']} "
                f"--add --title \"{d['title']}\" --criteria \"...\"")
        inputs = [p for p in json.loads(d["inputs"] or "[]") if p.strip()]
        if not inputs:
            try:
                inputs = [str(p) for p in prd_doc_paths(args.project)]
            except SystemExit:
                inputs = []
            if not inputs:
                raise SystemExit(
                    f"[ERR] {d['task_id']} 没有输入文件：--inputs 至少给一个已存在的路径，"
                    f"或先给 {args.project} 收 PRD")
        ns = argparse.Namespace(
            db=args.db, task_id=d["task_id"], project=d["project_id"], type=d["task_type"],
            title=d["title"], agent=d["agent"] or "执行01", executor=d["executor"],
            inputs=inputs, criteria=criteria,
            check=[json.dumps(c, ensure_ascii=False) for c in (json.loads(d["checks"] or "[]") if "checks" in d.keys() else [])] or None,
            allow=json.loads(d["allow_paths"] or "[]") or None,
            forbid=json.loads(d["forbid_paths"] or "[]") or None,
            forbid_note="", cmd=None, network=False, review=bool(d["review"]),
            depends_on=[], weight="standard", no_contract=False, unit=d["unit_id"] or None)
        code = cmd_create(ns)
        if code == 0:
            con.execute("DELETE FROM task_drafts WHERE project_id=? AND task_id=?",
                        (args.project, d["task_id"]))
            con.commit()
            print(f"[OK] 草稿 {d['task_id']} 已转正为工单，草稿清掉")
        return code

    if args.add:
        if not args.task_id or not args.title:
            raise SystemExit("[ERR] --add 需要 --task-id 和 --title")
        if not TASK_ID_RE.match(args.task_id):
            raise SystemExit(f"[ERR] task_id 不合规: {args.task_id}（形如 GULI-PROJ-001）")
        if con.execute("SELECT 1 FROM tasks WHERE task_id=?", (args.task_id,)).fetchone():
            raise SystemExit(f"[ERR] {args.task_id} 已经是正式工单，不用存草稿")
        criteria = [c.strip() for c in (args.criteria or []) if c and c.strip()]
        checks_raw = getattr(args, "check", None) or []
        checks = []
        for c in checks_raw:
            try:
                checks.append(json.loads(c) if isinstance(c, str) else c)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"[ERR] 草稿的机器校验不是合法 JSON：{c[:60]}（{exc}）")
        ts = now()
        old = con.execute("SELECT created_at FROM task_drafts WHERE project_id=? AND task_id=?",
                          (args.project, args.task_id)).fetchone()
        con.execute(
            "INSERT INTO task_drafts(project_id,task_id,task_type,title,executor,agent,unit_id,"
            "review,criteria,inputs,allow_paths,forbid_paths,note,checks,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(project_id,task_id) DO UPDATE SET "
            "task_type=excluded.task_type,title=excluded.title,executor=excluded.executor,"
            "agent=excluded.agent,unit_id=excluded.unit_id,review=excluded.review,"
            "criteria=excluded.criteria,inputs=excluded.inputs,allow_paths=excluded.allow_paths,"
            "forbid_paths=excluded.forbid_paths,note=excluded.note,checks=excluded.checks,"
            "updated_at=excluded.updated_at",
            (args.project, args.task_id, args.type, args.title, args.executor, args.agent or "",
             args.unit or "", 1 if args.review else 0, json.dumps(criteria, ensure_ascii=False),
             json.dumps([p.strip() for p in (args.inputs or []) if p.strip()], ensure_ascii=False),
             json.dumps(args.allow or [], ensure_ascii=False),
             json.dumps(args.forbid or [], ensure_ascii=False), args.note or "",
             json.dumps(checks, ensure_ascii=False),
             old[0] if old else ts, ts))
        con.commit()
        state = f"验收标准 {len(criteria)} 条，可 promote 转正" if criteria else \
            "验收标准 待补，不许开跑"
        print(f"[OK] 草稿 {args.project}/{args.task_id} {args.title}｜{state}"
              f"{f'｜机器校验 {len(checks)} 条' if checks else ''}")
        for c in criteria:
            print(f"  - {c}")
        return 0

    rows = con.execute("SELECT * FROM task_drafts WHERE project_id=? ORDER BY task_id",
                       (args.project,)).fetchall()
    if not rows:
        print(f"[INFO] {args.project} 没有拆单草稿")
        return 0
    todo = sum(1 for r in rows if not json.loads(r["criteria"] or "[]"))
    print(f"[INFO] {args.project} 草稿 {len(rows)} 条 · 验收标准待补 {todo} 条")
    for r in rows:
        crit = json.loads(r["criteria"] or "[]")
        mark = f"{len(crit)} 条标准" if crit else "待补·不许开跑"
        print(f"  {r['task_id']:<16} {r['title'][:22]:<24} {r['executor']:<12} "
              f"{(r['unit_id'] or '-'):<4} {mark}")
    return 0


def integrated_check(con, task, args, claim=None, hold=False):
    import approval_gate
    if getattr(args, "approval_profile", "legacy") != "integrated":
        if con.execute("SELECT 1 FROM approval_links WHERE task_id=?", (task["task_id"],)).fetchone():
            raise SystemExit("[ERR] 已关联版本的任务必须使用 --approval-profile integrated")
        return None
    scratch = ROOT.parent.resolve()
    if not args.db or not Path(args.db).resolve().is_relative_to(scratch) or \
       not EVIDENCE_ROOT.resolve().is_relative_to(scratch):
        raise SystemExit("[ERR] integrated 需要 scratch 内显式 --db 和 GULI_EVIDENCE_ROOT")
    try:
        return approval_gate.check(con, task, args.approval_profile, sha256_file, sha256_tree, claim, hold)
    except (ValueError, sqlite3.Error, approval_gate.pilot.PilotError) as exc:
        raise SystemExit(f"[ERR] 审批门禁: {exc}") from exc


def cmd_link_release(args) -> int:
    import approval_gate
    if args.approval_profile != "integrated" or not args.db or \
       not Path(args.db).resolve().is_relative_to(ROOT.parent.resolve()):
        raise SystemExit("[ERR] link-release 需要 integrated 和 scratch 内显式 --db")
    con = connect(args.db)
    task = get_task(con, args.task_id)
    try:
        approval_gate.link_task(con, task, args.scope, args.version, args.digest,
                                sha256_file, sha256_tree)
    except (ValueError, sqlite3.Error, approval_gate.pilot.PilotError) as exc:
        raise SystemExit(f"[ERR] 关联失败: {exc}") from exc
    print(f"[OK] {args.task_id} 关联 {args.scope} v{args.version}")
    return 0


def cmd_init(args) -> int:
    con = connect(args.db)
    init_db(con)
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    print(f"[OK] 数据库就绪: {Path(args.db or DEFAULT_DB).resolve()}")
    return 0


def cmd_create(args) -> int:
    con = connect(args.db)
    init_db(con)
    if not TASK_ID_RE.match(args.task_id):
        raise SystemExit(f"[ERR] task_id 不合规: {args.task_id}（形如 GULI-PROJ-001）")
    if con.execute("SELECT 1 FROM tasks WHERE task_id=?", (args.task_id,)).fetchone():
        raise SystemExit(f"[ERR] task_id 已存在，不可复用: {args.task_id}")

    # 闸门0：需求层——冻结过 PRD 的，必须已确认才许建单；建单挂上版本与整包哈希
    prd = prd_latest(con, args.project)
    prd_conf = prd_confirmed(con, args.project)
    prd_version, prd_hash = None, None
    if prd and prd["status"] == "frozen" and not getattr(args, "no_contract", False):
        raise SystemExit(
            f"[ERR] {args.project} 的 PRD v{prd['version']} 已冻结但未确认，不许建单\n"
            f"  taskctl prd-confirm --project {args.project} --version {prd['version']}")
    if prd_conf:
        drift = prd_drift(prd_conf)
        if drift:
            raise SystemExit(
                "[ERR] PRD 文档在确认之后被改过，确认已失效，先出新版再建单：\n"
                + "\n".join(f"  - {x}" for x in drift)
                + f"\n[HINT] taskctl prd-freeze --project {args.project} --change \"...\"")
        prd_version, prd_hash = prd_conf["version"], prd_conf["bundle_hash"]
        prd_note = f"prd=v{prd_version} hash={prd_hash[:12]}"
    else:
        prd_note = "prd=UNCONFIRMED"

    # 闸门1：没有项目合同不许建单（--no-contract 只给临时验证用，会写进事件）
    contract_note = ""
    if not getattr(args, "no_contract", False):
        probs = contract_problems(args.project)
        if probs:
            raise SystemExit("[ERR] 项目合同不合规：\n" + "\n".join(f"  - {p}" for p in probs))
        contract_note = f"contract={contract_path(args.project)}"
    else:
        contract_note = "contract=SKIPPED(--no-contract)"

    if not prd_conf:
        print(f"[WARN] {args.project} 还没有已确认的 PRD 版本，本单不挂需求版本"
              f"（画布第 3 段会一直显示待确认）")

    # 功能单元：给了 --unit 就必须已经编过号，不许现编
    unit_id = getattr(args, "unit", None) or None
    if unit_id:
        row = con.execute("SELECT name FROM units WHERE project_id=? AND unit_id=?",
                          (args.project, unit_id)).fetchone()
        if not row:
            raise SystemExit(
                f"[ERR] {args.project} 没有单元 {unit_id}；先编号：\n"
                f"  taskctl unit --project {args.project} --add {unit_id} --name \"叫什么\"")

    inputs, hashes = [], {}
    forbid = [Path(p).resolve() for p in (args.forbid or [])]
    for raw in args.inputs:
        p = Path(raw).resolve()
        if p.is_file():
            digest = sha256_file(p)
        elif p.is_dir():
            digest = sha256_tree(p)
        else:
            raise SystemExit(f"[ERR] 输入不存在: {p}")
        for f in forbid:
            try:
                p.relative_to(f)
                raise SystemExit(f"[ERR] 输入落在禁止范围: {p}")
            except ValueError:
                pass
        inputs.append(str(p))
        hashes[str(p)] = digest

    criteria = args.criteria
    if not criteria:
        raise SystemExit("[ERR] 至少一条验收标准")

    checks = []
    for raw in (args.check or []):
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"[ERR] --check 不是合法 JSON: {exc}")
        if "type" not in spec or "file" not in spec:
            raise SystemExit("[ERR] --check 必须含 type 与 file")
        checks.append(spec)

    scope = {"paths": [str(Path(p).resolve()) for p in (args.allow or ["."])],
             "commands": args.cmd or [],
             "network": bool(args.network)}
    forbidden = {"paths": [str(f) for f in forbid], "notes": args.forbid_note or ""}

    weight = getattr(args, "weight", None) or "standard"
    if weight not in ("light", "standard", "heavy"):
        raise SystemExit(f"[ERR] --weight 只能是 light/standard/heavy，收到 {weight}")
    if weight == "light" and getattr(args, "review", False):
        raise SystemExit("[ERR] light 单不要同时开 --review，二选一")
    depends_on = list(getattr(args, "depends_on", None) or [])
    for dep in depends_on:
        if dep == args.task_id:
            raise SystemExit("[ERR] 不能依赖自己")
        if not con.execute("SELECT 1 FROM tasks WHERE task_id=?", (dep,)).fetchone():
            raise SystemExit(f"[ERR] 依赖的工单不存在: {dep}（先建被依赖的单）")

    # 岗位归一：--agent 给槽位号（执行01）也行，落库统一用槽位名，换模型不改岗位身份
    agent_name, slot = resolve_agent(args.agent)
    if slot is not None:
        if not slot.get("enabled"):
            raise SystemExit(f"[ERR] 槽位 {slot.get('slot')}（{slot.get('name')}）处于停用，先 slot enable")
        if slot.get("executor") and slot["executor"] != args.executor:
            print(f"[WARN] 槽位 {slot.get('slot')} 登记的执行器是 {slot['executor']}，本次用的是 {args.executor}")

    task = {
        "task_id": args.task_id,
        "project_id": args.project,
        "task_type": args.type,
        "title": args.title,
        "assigned_agent": agent_name,
        "executor": args.executor,
        "input_files": inputs,
        "input_hashes": hashes,
        "allowed_scope": scope,
        "forbidden_scope": forbidden,
        "acceptance_criteria": criteria,
        "checks": checks,
        "depends_on": depends_on,
        "weight": weight,
        "attempt_id": "A01",
        "parent_attempt": None,
        "execution_status": "PENDING",
        "approval_status": "none",
        "execution_identity": {"claimed": None, "observed": None},
        "timestamps": {"created": now(), "assigned": None, "started": None,
                       "finished": None, "verified": None, "approved": None},
    }

    con.execute(
        """INSERT INTO tasks(task_id,project_id,task_type,title,assigned_agent,executor,
        input_files,input_hashes,allowed_scope,forbidden_scope,acceptance_criteria,
        execution_status,approval_status,attempt_id,checks,review_required,
        depends_on,weight,created_at,updated_at,owner_agent,prd_version,prd_hash,unit_id)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (task["task_id"], task["project_id"], task["task_type"], task["title"],
         task["assigned_agent"], task["executor"], j(inputs), j(hashes), j(scope),
         j(forbidden), j(criteria), "PENDING", "none", "A01", j(checks),
         1 if getattr(args, "review", False) else 0, j(depends_on), weight,
         task["timestamps"]["created"], task["timestamps"]["created"], OWNER_ID,
         prd_version, prd_hash, unit_id),
    )
    con.execute(
        "INSERT INTO attempts(attempt_id,task_id,executor,status) VALUES(?,?,?,?)",
        ("A01", task["task_id"], args.executor, "PENDING"),
    )
    record_event(con, task["task_id"], "A01", None, "PENDING", "taskctl",
                 f"{contract_note} {prd_note}")
    con.commit()

    write_json(evidence_dir(task["task_id"], "A01") / "request.json", task)
    ledger_append(task["task_id"], "A01", "created", "taskctl", {
        "project": task["project_id"], "type": task["task_type"], "title": task["title"],
        "agent": task["assigned_agent"], "executor": task["executor"],
        "review_required": bool(getattr(args, "review", False)),
        "weight": weight,
        "inputs": [{"path": p, "sha256": h} for p, h in hashes.items()],
        "contract": contract_note,
        "prd": prd_note,
    })
    review_tag = " 需独立复审" if getattr(args, "review", False) else ""
    if weight == "light":
        review_tag += "（轻活单：complete 后直接 VERIFIED，不进复审/审批）"
    print(f"[OK] 创建 {task['task_id']} attempt=A01 权重={weight} 输入 {len(inputs)} 个，状态 PENDING{review_tag}")
    print(f"[INFO] {prd_note}")
    return 0


DISPATCH_PROMPT = """【工单】{task_id} / {attempt}
@{agent} 本工单只由你执行，其他 Bot 请不要回复、不要抢答。
执行器：{executor}（{agent}）
任务：{title}

执行要求（逐条遵守）：
{requirements}

输出要求：
1) 只输出一个 JSON，不要代码块标记，不要任何解释文字。
2) JSON 必须包含这些字段：
{fields}
3) {execution_rules}

完成后直接给出上述 JSON 作为回复。"""

HANDOFF_PROMPT = """【转交】{task_id} / {attempt} → {to}
@{to} 以下内容由 {frm} 原样转交，不是改写稿。

硬线（违反即整条退回）：
1) 收到的是原文：不改写、不摘要、不补句、不加「主脑意见」。要提意见另起一行写「【转交人意见】」，与原文分开。
2) 判定结果回来时原样回传，不要替对方总结成「通过/不通过」。
3) 字数、条数、金额、编号一律自己复算，不采信转述数字（转述数字只可作为被审对象）。

转交原因：{reason}
"""


def _cli(*argv: str) -> int:
    cmd = [sys.executable, "-B", str(ROOT / "scripts" / "taskctl.py"), *argv]
    return subprocess.run(cmd, capture_output=True, text=True).returncode


def _cli_out(*argv: str) -> tuple[int, str]:
    cmd = [sys.executable, "-B", str(ROOT / "scripts" / "taskctl.py"), *argv]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def plan_budget(plan: dict) -> dict:
    """计划的预算闸：单数、轮数、并发。超了就在建单前停下。"""
    specs = plan.get("tasks") or []
    budget = plan.get("budget") or {}
    limits = {
        "max_tasks": int(budget.get("max_tasks", 12)),
        "max_rounds": int(budget.get("max_rounds", 6)),
        "max_concurrency": int(budget.get("max_concurrency", 4)),
    }
    if len(specs) > limits["max_tasks"]:
        raise SystemExit(f"[ERR] 超预算：plan 有 {len(specs)} 单，上限 {limits['max_tasks']} 单"
                         "（budget.max_tasks）")
    if not 1 <= limits["max_concurrency"] <= 8:
        raise SystemExit("[ERR] budget.max_concurrency 允许 1–8")
    if limits["max_rounds"] < 1:
        raise SystemExit("[ERR] budget.max_rounds 至少 1")
    return limits


# ---------------------------------------------------------------- 岗位槽位
# 槽位是身份，模型是属性：换模型只改 model 字段，槽位名和 bot_id 不动。
# 这样就不用为了换模型去改名、改 mcp.json、重启 DSH。
DEFAULT_BOTS = {"slots": [
    {"slot": "执行01", "name": "谷粒·执行01", "role": "exec", "executor": "minimax-api",
     "model": "MiniMax-M3.1-Flash", "bot_id": None, "enabled": True},
    {"slot": "复审01", "name": "谷粒·复审01", "role": "review", "executor": "codex",
     "model": "gpt-6.2-sol", "bot_id": None, "enabled": True},
]}


def load_bots() -> dict:
    if not BOTS_PATH.is_file():
        write_json(BOTS_PATH, DEFAULT_BOTS)
        return json.loads(json.dumps(DEFAULT_BOTS))
    data = json.loads(BOTS_PATH.read_text(encoding="utf-8"))
    data.setdefault("slots", [])
    return data


def find_slot(key: str | None, data: dict | None = None) -> dict | None:
    """按槽位号（执行01）、全名（谷粒·执行01-MMX）或序号都能认出来。"""
    if not key:
        return None
    slots = (data if data is not None else load_bots())["slots"]
    for s in slots:
        names = {s.get("slot"), s.get("name")}
        if key in names:
            return s
    for s in slots:
        if key.startswith(str(s.get("name") or "")) or str(s.get("name") or "").startswith(key):
            if len(key) >= 4:
                return s
    return None


def resolve_agent(name: str) -> tuple[str, dict | None]:
    """把岗位名归一：给了槽位号就换成槽位名；认不出就原样返回。"""
    slot = find_slot(name)
    if slot is None:
        return name, None
    return str(slot.get("name") or name), slot


def cmd_slot(args) -> int:
    data = load_bots()
    slots = data["slots"]
    action = args.action
    if action == "list":
        print(f"{'槽位':<8}{'岗位名':<16}{'角色':<8}{'执行器':<14}{'模型':<24}{'启用':<5}BOT_ID  模板")
        for s in slots:
            print(f"{s.get('slot',''):<8}{s.get('name',''):<16}{s.get('role',''):<8}"
                  f"{s.get('executor',''):<14}{s.get('model',''):<24}"
                  f"{'✅' if s.get('enabled') else '⏸':<5}{s.get('bot_id') or '-':<8}"
                  f"{s.get('instructions') or '-'}")
        return 0

    slot = find_slot(getattr(args, "slot", None), data)
    if action == "bind":
        if slot is None and not args.name:
            raise SystemExit("[ERR] 新建槽位需要 --name（已有槽位只改模型不必再给名字）")
        if slot is None:
            slot = {"slot": args.slot or args.name, "name": args.name, "role": args.role or "exec",
                    "executor": args.executor, "model": args.model, "bot_id": args.bot_id,
                    "instructions": args.instructions, "enabled": True}
            slots.append(slot)
        else:
            for key, value in (("name", args.name), ("role", args.role), ("executor", args.executor),
                               ("model", args.model), ("bot_id", args.bot_id),
                               ("instructions", args.instructions)):
                if value:
                    slot[key] = value
        if args.instructions and not (ROOT / args.instructions).is_file():
            raise SystemExit(f"[ERR] 模板文件不存在: {args.instructions}")
        if args.disabled:
            slot["enabled"] = False
        if args.enabled:
            slot["enabled"] = True
        save_bots(data)
        print(f"[OK] 槽位 {slot['slot']} → {slot['name']} ｜ {slot['executor']}/{slot['model']}"
              f" ｜ {'启用' if slot.get('enabled') else '停用'}")
        return 0

    if slot is None:
        raise SystemExit(f"[ERR] 没有这个槽位: {args.slot}（先 slot bind，或 slot list 看现有）")
    if action == "brief":
        print(f"槽位 {slot['slot']} ｜ {slot['name']} ｜ {slot['executor']}/{slot['model']}"
              f" ｜ 模板 {slot.get('instructions') or '（未绑定，需人工写指令）'}")
        if slot.get("instructions"):
            p = ROOT / slot["instructions"]
            if not p.is_file():
                raise SystemExit(f"[ERR] 模板文件不存在: {slot['instructions']}")
            print()
            print(p.read_text(encoding="utf-8"))
        return 0
    if action in ("enable", "disable"):
        slot["enabled"] = action == "enable"
        save_bots(data)
        print(f"[OK] {slot['slot']}（{slot['name']}）→ {'启用' if slot['enabled'] else '停用；bot_id 保留，不删不重建'}")
        return 0
    if action == "remove":
        data["slots"] = [s for s in slots if s is not slot]
        save_bots(data)
        print(f"[OK] 删除槽位 {slot['slot']}（{slot['name']}）")
        return 0
    raise SystemExit(f"[ERR] 未知 action: {action}")


def save_bots(data: dict) -> None:
    write_json(BOTS_PATH, data)


def plan_stages(plan: dict) -> list[dict]:
    """计划的阶段闸（对标 ds-bot 的 goals.stages）：每段一句验收标准，任务必须真实存在。"""
    stages = plan.get("stages") or []
    known = {s["task_id"] for s in (plan.get("tasks") or [])}
    for i, st in enumerate(stages, 1):
        if not st.get("name"):
            raise SystemExit(f"[ERR] 第 {i} 个 stage 缺 name")
        if not st.get("acceptance"):
            raise SystemExit(f"[ERR] stage「{st.get('name')}」缺 acceptance（一句可观察的验收标准）")
        unknown = [t for t in (st.get("tasks") or []) if t not in known]
        if unknown:
            raise SystemExit(f"[ERR] stage「{st['name']}」引用了 plan 里没有的单: {', '.join(unknown)}")
    return stages


def cmd_squad(args) -> int:
    """一句话召集：按 plan.json 建单 → 派人 → 按依赖分轮并行跑 → 汇总。

    plan.json:
      {"project": "DEMO",
       "tasks": [{"task_id","type","title","agent","executor","inputs","criteria",
                  "checks":[...],"depends_on":[...],"review":true}]}
    """
    plan_path = Path(args.plan)
    if not plan_path.is_file():
        raise SystemExit(f"[ERR] plan 文件不存在: {plan_path}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    project = args.project or plan.get("project")
    if not project:
        raise SystemExit("[ERR] 缺 project（--project 或 plan.project）")
    specs = plan.get("tasks") or []
    if not specs:
        raise SystemExit("[ERR] plan 里没有 tasks")

    limits = plan_budget(plan)
    stages = plan_stages(plan)
    max_rounds, max_workers = limits["max_rounds"], limits["max_concurrency"]
    print(f"预算：{len(specs)}/{limits['max_tasks']} 单，最多 {max_rounds} 轮，并发 {max_workers}")

    db = ["--db", args.db] if args.db else []
    # 1) 建单 + 派人（顺序做，失败即停，不做半截队伍）
    for spec in specs:
        argv = ["create", "--task-id", spec["task_id"], "--project", project,
                "--type", spec.get("type", "code"), "--title", spec["title"],
                "--agent", spec.get("agent", "谷粒·执行01-MMX"),
                "--executor", spec.get("executor", "minimax-api"),
                "--inputs", *[str(Path(p).resolve()) for p in spec.get("inputs", [])],
                "--criteria", *spec["criteria"]]
        for c in (spec.get("checks") or []):
            argv += ["--check", json.dumps(c, ensure_ascii=False)]
        if spec.get("allow"):
            argv += ["--allow", *spec["allow"]]
        if spec.get("depends_on"):
            argv += ["--depends-on", *spec["depends_on"]]
        if spec.get("review"):
            argv += ["--review"]
        code, out = _cli_out(*db, *argv)
        if code != 0:
            print(out.strip())
            raise SystemExit(f"[ERR] 建单失败: {spec['task_id']}，队伍不解散，已建的单保留")
        print(out.strip().splitlines()[-1])
        code2, out2 = _cli_out(*db, "assign", "--task", spec["task_id"],
                               "--agent", spec.get("agent", "谷粒·执行01-MMX"),
                               "--executor", spec.get("executor", "minimax-api"))
        if code2 != 0:
            print(out2.strip())
            raise SystemExit(f"[ERR] 派人失败: {spec['task_id']}")

    # 2) 按依赖分轮并行执行
    rounds, results = 0, {}
    pending = [s["task_id"] for s in specs]
    while pending:
        rounds += 1
        if rounds > max_rounds:
            raise SystemExit(f"[ERR] 超预算：已跑 {max_rounds} 轮，仍有 {len(pending)} 单未完成，停下等人工确认")
        con = connect(args.db)
        ready, blocked = [], []
        for tid in pending:
            task = get_task(con, tid)
            if task["execution_status"] in ("VERIFIED", "OWNER_APPROVED"):
                blocked.append((tid, "已完成"))
                continue
            if task["execution_status"] == "FAILED":
                blocked.append((tid, "执行失败，需 retry"))
                continue
            unmet = deps_unmet(con, task)
            (blocked if unmet else ready).append((tid, f"等 {', '.join(unmet)}") if unmet else tid)
        con.close()
        if not ready:
            break
        print(f"--- 第 {rounds} 轮并行：{', '.join(ready)}")
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(max_workers, len(ready))) as pool:
            futs = {pool.submit(_cli_out, *db, "run", "--task", tid): tid for tid in ready}
            for fut in concurrent.futures.as_completed(futs):
                tid = futs[fut]
                code, out = fut.result()
                line = next((l for l in out.splitlines() if l.startswith("[OK]") or l.startswith("[ERR]")
                             or "exit=" in l), out.strip().splitlines()[-1] if out.strip() else "")
                results[tid] = line
                print(f"  {tid}: {line}")
                if code == 0:
                    _cli(*db, "complete", "--task", tid)
                    if args.verify:
                        vcode, vout = _cli_out(*db, "verify", "--task", tid)
                        print(f"    verify {'OK' if vcode == 0 else 'FAIL'}: "
                              f"{vout.strip().splitlines()[-1] if vout.strip() else ''}")
        pending = [t for t in pending if t not in ready]

    # 3) 汇总
    con = connect(args.db)
    print("\n=== 召集汇总 ===")
    for spec in specs:
        t = get_task(con, spec["task_id"])
        deps = f" 依赖 {','.join(t['depends_on'])}" if t.get("depends_on") else ""
        print(f"| {t['task_id']} | {t['executor']} | {t['execution_status']} |{deps}")
    if stages:
        print("\n阶段（每段一句验收，全绿才算这一段过）:")
        for st in stages:
            ids = st.get("tasks") or [s["task_id"] for s in specs]
            done = [i for i in ids if get_task(con, i)["execution_status"] in ("VERIFIED", "OWNER_APPROVED")]
            mark = "✅" if len(done) == len(ids) else "⏳"
            print(f"  {mark} {st['name']}（{len(done)}/{len(ids)}）｜ {st['acceptance']}")
    con.close()
    stuck = [t for t, _ in (blocked if 'blocked' in dir() else [])]
    if stuck:
        print(f"[WARN] 仍未开跑: {', '.join(stuck)}（依赖未清或已失败，需人工介入）")
    print(f"[OK] 召集完成，共 {rounds} 轮")
    return 0


def cmd_dispatch(args) -> int:
    """把任务信封经 MCP 派给 Bot，并抓回执落盘（不伪造执行器自产回执）。"""
    import mcp_client as mc
    if args.approval_profile == "integrated":
        from urllib.parse import urlparse
        endpoint = urlparse(mc.ENDPOINT)
        if endpoint.scheme != "http" or endpoint.hostname != "127.0.0.1" or \
           endpoint.path != "/mcp" or not endpoint.port or not os.environ.get("GULI_MCP_ENDPOINT"):
            raise SystemExit("[ERR] integrated 只允许显式 localhost MCP stub endpoint")

    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] not in ("ASSIGNED", "ACCEPTED"):
        raise SystemExit(f"[ERR] 当前状态 {task['execution_status']} 不允许派单")
    link = integrated_check(con, task, args, claim="dispatch")
    if task["execution_status"] == "ASSIGNED":
        set_status(con, args.task_id, "ACCEPTED", "orchestrator")

    attempt = task["attempt_id"]
    ev = evidence_dir(task["task_id"], attempt)
    mcp_dir = ev / "mcp"
    mcp_dir.mkdir(parents=True, exist_ok=True)

    requirements = args.requirements or "\n".join(f"- {c}" for c in task["acceptance_criteria"])
    task_type = task.get("task_type", "")
    is_code_task = task_type in ("code", "test")
    repo = ""
    if task.get("input_files"):
        first = Path(task["input_files"][0])
        repo = str(first if first.is_dir() else first.parent)
    elif task.get("allowed_scope", {}).get("paths"):
        repo = str(Path(task["allowed_scope"]["paths"][0]))
    commands = task.get("allowed_scope", {}).get("commands") or []
    if is_code_task:
        extra = [f"- 仓库根：{repo or '工单指定仓库'}"]
        if commands:
            extra.append(f"- 允许运行的命令：{'；'.join(commands)}")
        extra.append("- 只改验收标准允许的文件；不得改测试来迎合结果；不得 commit、不得安装依赖、不得越界。")
        extra.append("- 必须交出：测试命令、完整测试输出、退出码、git status --short、git diff。")
        requirements = (requirements + "\n" + "\n".join(extra)).strip()
        fields = args.fields or (
            '{"task_id": "string", "status": "PASS|FAIL", "changed_files": ["string"], '
            '"test_command": "string", "test_exit_code": 0, "diff": "string", "notes": "string"}'
        )
        execution_rules = (
            f"允许在仓库根 {repo or '工单指定路径'} 内读取文件、修改允许的文件并运行命令；"
            "不要越界、不要调用其他 Bot、不要扩散到别的话题。"
        )
    else:
        fields = args.fields or '{"task_id": "string", "echo": "OK"}'
        execution_rules = "不要读写文件系统，不要调用其他 Bot，不要扩散到别的话题。"
    text = DISPATCH_PROMPT.format(
        task_id=task["task_id"], attempt=attempt, executor=task["executor"],
        agent=task["assigned_agent"], title=task["title"],
        requirements=requirements, fields=fields, execution_rules=execution_rules,
    )
    if link:
        text += (f"\n\n隔离集成回执必须是 JSON：task_id={task['task_id']}、"
                 f"attempt_id={attempt}、scope={link['scope']}、version={link['version']}、"
                 f"release_digest={link['digest']}、status=PASS、checks=验收 JSON。")

    fp = mc.token_fp()
    sent_at = now()
    (mcp_dir / "prompt.txt").write_text(text, encoding="utf-8")
    write_json(ev / "request.json", {
        "task_id": task["task_id"], "attempt_id": attempt, "group": args.group,
        "executor": task["executor"], "agent": task["assigned_agent"],
        "title": task["title"], "acceptance_criteria": task["acceptance_criteria"],
        "checks": task.get("checks") or [], "prompt": text,
        "issued_at": sent_at, "issued_by": OWNER_ID,
    })
    target = {"bot": args.bot} if args.bot else {"group": args.group}
    try:
        if link:
            # Hold the authority's SQLite write lock through the external send.
            # A major release cannot become current between this check and send.
            integrated_check(con, task, args, hold=True)
        payload, raw = mc.tool_text("send_to_bot" if args.bot else "send_to_group",
                                    {**target, "text": text})
        if link:
            con.commit()
    except mc.McpError as exc:
        if link:
            con.rollback()
        raise SystemExit(f"[ERR] 派单失败: {exc}")
    write_json(mcp_dir / "send.json", {"sent_at": sent_at, "payload": payload, "raw": raw,
                                      "token_fp": fp, "endpoint": mc.ENDPOINT})
    after = int(payload.get("after") or int(time.time() * 1000))

    con.execute("UPDATE attempts SET status='RUNNING', started_at=?, evidence_dir=? "
                "WHERE task_id=? AND attempt_id=?",
                (sent_at, str(ev), task["task_id"], attempt))
    set_status(con, args.task_id, "RUNNING", f"executor:{task['executor']}", "mcp dispatch")

    relay = None
    for i in range(1, args.polls + 1):
        try:
            if args.bot:
                # 点对点直发：Bot 的回复在 read_chat 里，wait_for_reply 只报忙闲
                wp, wraw = mc.tool_text("read_chat", {"bot": args.bot})
                bots_msgs = [m for m in (wp.get("messages") or []) if m.get("kind") == "bot"
                             and (m.get("time") or 0) >= after]
                if bots_msgs:
                    relay = _relay_from(bots_msgs[-1], task, attempt, sent_at, fp, after, args.bot,
                                        None)
                write_json(mcp_dir / f"read_{i}.json", {"payload": wp, "raw": wraw})
                if relay:
                    break
                time.sleep(min(args.wait, 15))
                continue
            wp, wraw = mc.tool_text("wait_for_reply", {"group": args.group, "after": after,
                                                       "timeoutSeconds": args.wait})
        except mc.McpError as exc:
            raise SystemExit(f"[ERR] 等待回执失败: {exc}")
        write_json(mcp_dir / f"wait_{i}.json", {"payload": wp, "raw": wraw})
        msgs = [m for m in (wp.get("messages") or []) if m.get("kind") != "user"]
        if msgs:
            picked = [m for m in msgs if m.get("from") == task["assigned_agent"]] or msgs
            if link:
                try:
                    import approval_gate
                    if picked[-1].get("from") != task["assigned_agent"] or \
                       int(picked[-1].get("time") or 0) < after:
                        raise ValueError("receipt sender/time mismatch")
                    approval_gate.receipt(picked[-1].get("text", ""), task, link)
                except (ValueError, json.JSONDecodeError) as exc:
                    raise SystemExit(f"[ERR] 回执不匹配: {exc}")
            relay = _relay_from(picked[-1], task, attempt, sent_at, fp, after, None, args.group)
            break
        after = int(wp.get("after") or after)
        # done=true 只代表"当前没人干活"，不代表收到回执，所以继续下一轮

    if relay is None:
        con.execute("UPDATE attempts SET status='FAILED', finished_at=?, failure_reason=? "
                    "WHERE task_id=? AND attempt_id=?",
                    (now(), f"{args.polls} 轮等待未收到回执", task["task_id"], attempt))
        con.commit()
        set_status(con, args.task_id, "FAILED", "orchestrator", "MCP 等待超时未收到回执")
        print(f"[FAIL] {task['task_id']} 未收到回执（证据 {mcp_dir}）")
        return 1

    write_json(ev / "relay.json", relay)
    if link:
        con.execute("UPDATE integrated_claims SET state='received', receipt_sha256=? "
                    "WHERE task_id=? AND version=? AND attempt_id=? AND state='uncertain'",
                    (hashlib.sha256(relay["reply_text"].encode()).hexdigest(),
                     task["task_id"], link["version"], attempt))
    con.commit()
    print(f"[OK] {task['task_id']} 收到回执 from={relay['reply_from']} at={relay['reply_at']} "
          f"({len(relay['reply_text'])} 字)")
    return 0


def _relay_from(m: dict, task: dict, attempt: str, sent_at: str, fp: str, after: int,
                bot: str | None, group: str | None) -> dict:
    """把一条 Bot/MCP 消息整理成回执信封（来源如实记录，不臆造执行器自产）。"""
    import mcp_client as mc

    reply_at = datetime.fromtimestamp((m.get("time") or 0) / 1000).astimezone()
    return {
        "task_id": task["task_id"], "attempt_id": attempt,
        "group": group, "bot": bot,
        "sent_at": sent_at, "reply_at": reply_at.isoformat(timespec="seconds"),
        "reply_from": m.get("from") or bot, "reply_text": m.get("text", ""),
        "after": after, "endpoint": mc.ENDPOINT, "token_fp": fp,
    }


def _parse_json_block(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def cmd_assign(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] not in ("PENDING", "FAILED", "BLOCKED"):
        raise SystemExit(f"[ERR] 当前状态 {task['execution_status']} 不允许分配")
    agent_name, slot = resolve_agent(args.agent)
    if slot is not None and not slot.get("enabled"):
        raise SystemExit(f"[ERR] 槽位 {slot.get('slot')}（{slot.get('name')}）处于停用，先 slot enable")
    con.execute("UPDATE tasks SET assigned_agent=?, executor=? WHERE task_id=?",
                (agent_name, args.executor, args.task_id))
    con.execute("UPDATE attempts SET executor=? WHERE task_id=? AND attempt_id=?",
                (args.executor, args.task_id, task["attempt_id"]))
    via = getattr(args, "note", "") or ""
    set_status(con, args.task_id, "ASSIGNED", "orchestrator",
               f"派给 {agent_name}（{args.executor}）" + (f"｜{via}" if via else ""))
    print(f"[OK] {args.task_id} -> ASSIGNED agent={agent_name} executor={args.executor}")
    return 0


def cmd_accept(args) -> int:
    con = connect(args.db)
    set_status(con, args.task_id, "ACCEPTED", "executor")
    print(f"[OK] {args.task_id} -> ACCEPTED")
    return 0


def deps_unmet(con: sqlite3.Connection, task: dict) -> list[str]:
    """依赖未清 = 被依赖的单还不是 VERIFIED / OWNER_APPROVED。"""
    unmet = []
    for dep in (task.get("depends_on") or []):
        row = con.execute("SELECT execution_status FROM tasks WHERE task_id=?", (dep,)).fetchone()
        status = row["execution_status"] if row else "MISSING"
        if status not in ("VERIFIED", "OWNER_APPROVED"):
            unmet.append(f"{dep}({status})")
    return unmet


def cmd_run(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    unmet = deps_unmet(con, task)
    if unmet:
        raise SystemExit(f"[ERR] 依赖未清，不能开跑: {', '.join(unmet)}（被依赖的单先 verify 完）")
    if task["execution_status"] not in ("ASSIGNED", "ACCEPTED"):
        raise SystemExit(f"[ERR] 当前状态 {task['execution_status']} 不允许执行")
    integrated_check(con, task, args, claim="run")
    via = getattr(args, "note", "") or ""
    if task["execution_status"] == "ASSIGNED":
        set_status(con, args.task_id, "ACCEPTED", "executor",
                   f"开工" + (f"｜{via}" if via else ""))

    name = task["executor"] or "mock"
    if name not in EXECUTOR_SCRIPTS:
        raise SystemExit(f"[ERR] 执行器 {name} 不支持本地 run：Bot 通道请用 taskctl dispatch")

    attempt = task["attempt_id"]
    ev = evidence_dir(task["task_id"], attempt)
    work = ev / "work"
    work.mkdir(parents=True, exist_ok=True)
    con.execute("UPDATE attempts SET status='RUNNING', started_at=?, evidence_dir=? WHERE task_id=? AND attempt_id=?",
                (now(), str(ev), task["task_id"], attempt))
    set_status(con, args.task_id, "RUNNING", f"executor:{task['executor']}")

    # 把输入拷进隔离工作区（执行器只在这里动手）
    staged = []
    for src in task["input_files"]:
        dst = work / Path(src).name
        shutil.copy2(src, dst)
        staged.append(str(dst))

    req = dict(task)
    req["input_files"] = staged
    req["input_hashes"] = {str(Path(s).name): task["input_hashes"][o]
                           for s, o in zip(staged, task["input_files"])}
    write_json(ev / "request.json", req)

    cmd = [sys.executable, "-B", str(ROOT / "scripts" / EXECUTOR_SCRIPTS[name]),
           "--task-file", str(ev / "request.json"),
           "--workdir", str(work), "--outdir", str(ev),
           "--executor", task["executor"] or "mock"]

    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(work))
    log = [f"$ {' '.join(cmd)}", f"exit_code={proc.returncode}", "--- stdout ---",
           proc.stdout or "", "--- stderr ---", proc.stderr or ""]
    (ev / "console.log").write_text("\n".join(log), encoding="utf-8")

    result_path = ev / "result.json"
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    observed = result.get("observed_identity")
    claimed = result.get("claimed_identity")
    outputs = [o["path"] for o in result.get("outputs", [])]
    out_hashes = {o["path"]: o["sha256"] for o in result.get("outputs", [])}

    con.execute(
        """UPDATE attempts SET status=?, finished_at=?, exit_code=?, observed_identity=?,
        claimed_identity=?, output_files=?, output_hashes=?, console_log=?, failure_reason=?
        WHERE task_id=? AND attempt_id=?""",
        ("COMPLETED" if proc.returncode == 0 else "FAILED", now(), proc.returncode,
         j(observed) if observed else None, j(claimed) if claimed else None,
         j(outputs), j(out_hashes), str(ev / "console.log"),
         None if proc.returncode == 0 else (result.get("failure_reason") or "executor exited non-zero"),
         task["task_id"], attempt),
    )
    con.commit()

    if proc.returncode != 0:
        set_status(con, task["task_id"], "FAILED", f"executor:{task['executor']}",
                   f"exit_code={proc.returncode}")
        print(f"[FAIL] {task['task_id']} 执行失败 exit={proc.returncode}，证据 {ev}")
        return 1

    print(f"[OK] {task['task_id']} 执行完成 exit=0，产物 {len(outputs)} 个，证据 {ev}")
    return 0


def _finish_from_relay(con: sqlite3.Connection, task: dict, args) -> int:
    """把 MCP 抓回的回执固化为交付物与 mcp-relay 回执（来源如实标注）。"""
    from collect_identity import collect

    at = get_attempt(con, task["task_id"])
    ev = Path(at["evidence_dir"] or evidence_dir(task["task_id"], at["attempt_id"]))
    relay_path = ev / "relay.json"
    if not relay_path.is_file():
        raise SystemExit(f"[ERR] 找不到 relay.json（先 dispatch）: {relay_path}")
    relay = json.loads(relay_path.read_text(encoding="utf-8"))

    reply_txt = ev / "reply.txt"
    reply_txt.write_text(relay.get("reply_text", ""), encoding="utf-8")

    outputs, out_hashes = [], {}
    try:
        payload = _parse_json_block(relay.get("reply_text", ""))
        exit_code, reason = 0, None
    except Exception as exc:  # noqa: BLE001
        payload, exit_code, reason = None, 1, f"回执不是合法 JSON: {exc}"

    if payload is not None:
        out = ev / "result_from_executor.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        outputs.append(str(out))
        out_hashes[str(out)] = sha256_file(out)

    claimed = {"executor": task["executor"], "agent": task["assigned_agent"],
               "model": at.get("model"), "declared_by": "task-envelope"}
    observed = collect(f"relay:{task['executor']}")
    observed["observer"] = "factory-relay"
    observed["note"] = "pid 为工厂中继进程，非执行器进程；执行器模型身份由 MCP 通道回传，未经签名"

    result = {
        "protocol_version": "0.1",
        "task_id": task["task_id"],
        "attempt_id": at["attempt_id"],
        "executor": task["executor"],
        "exit_code": exit_code,
        "source": "mcp-relay",
        "observer": "factory-relay",
        "transport": {
            "endpoint": relay.get("endpoint"),
            "token_fp": relay.get("token_fp"),
            "evidence_dir": str(ev / "mcp"),
            "sent_at": relay.get("sent_at"),
            "reply_at": relay.get("reply_at"),
            "after": relay.get("after"),
            "reply_from": relay.get("reply_from"),
        },
        "outputs": [{"path": p, "bytes": Path(p).stat().st_size, "sha256": h}
                    for p, h in out_hashes.items()],
        "stdout_sha256": sha256_file(reply_txt),
        "stderr_sha256": None,
        "observed_identity": observed,
        "claimed_identity": claimed,
        "failure_reason": reason,
        "created_at": now(),
    }
    write_json(ev / "result.json", result)

    con.execute(
        """UPDATE attempts SET status=?, finished_at=?, exit_code=?, observed_identity=?, claimed_identity=?,
        output_files=?, output_hashes=?, console_log=?, failure_reason=?, evidence_dir=?
        WHERE task_id=? AND attempt_id=?""",
        ("COMPLETED" if exit_code == 0 else "FAILED", now(), exit_code, j(observed), j(claimed),
         j(outputs), j(out_hashes), str(reply_txt), reason, str(ev), task["task_id"], at["attempt_id"]),
    )
    con.commit()

    if exit_code != 0:
        set_status(con, task["task_id"], "FAILED", f"executor:{task['executor']}", reason)
        print(f"[FAIL] {task['task_id']} 回执不可用：{reason}")
        return 1
    return 0


def cmd_complete(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    integrated_check(con, task, args)
    if task["execution_status"] != "RUNNING":
        raise SystemExit(f"[ERR] 只有 RUNNING 才能 complete，当前 {task['execution_status']}")
    if getattr(args, "relay", False):
        rc = _finish_from_relay(con, task, args)
        if rc != 0:
            return rc
    at = get_attempt(con, args.task_id)
    if (at.get("exit_code") or 0) != 0:
        raise SystemExit("[ERR] attempt 退出码非 0，不能 complete")
    for path, expect in (at.get("output_hashes") or {}).items():
        p = Path(path)
        if not p.is_file():
            raise SystemExit(f"[ERR] 交付物缺失: {p}")
        if sha256_file(p) != expect:
            raise SystemExit(f"[ERR] 交付物哈希不符: {p}")
    # 交付物指纹先入账，再改状态：复审只认指纹，不认被截断的副本
    prints = deliverables_fingerprint(at.get("output_files") or [])
    ledger_append(args.task_id, at["attempt_id"], "deliverables", "executor", {"files": prints})
    set_status(con, args.task_id, "COMPLETED", "executor", f"outputs={len(at.get('output_files') or [])}")
    problems = ledger_problems(args.task_id, at["attempt_id"])
    if problems:
        raise SystemExit("[ERR] 账本不完整，不得收口：\n" + "\n".join(f"  - {p}" for p in problems))
    if is_light(task):
        set_status(con, args.task_id, "VERIFIED", "taskctl",
                   "轻活单：按权重跳过复审与 Owner 审批")
        print(f"[OK] {args.task_id} -> VERIFIED（轻活单直通，交付物 {len(prints)} 个已记账）")
        return 0
    print(f"[OK] {args.task_id} -> COMPLETED（交付物 {len(prints)} 个已记账）")
    return 0


REVIEW_PROMPT = """【独立复审】{task_id} / {attempt}
@{reviewer} 你只做复审，不执行任务、不改写产物、不调用其他 Bot。其他 Bot 不要回复。

项目：{project}（projectId={project}）。本条就是该项目的复审派单，直接按下面标准判，
不必另找项目群、不必要求补充 projectId；缺的只是这份提示词，不是你的权限。

原始目标：{title}
验收标准：
{criteria}
明确不做的事：
{forbidden}

交付物指纹（判定以指纹和本地文件为准）：
{fingerprint}

复审方法：
1) 先核对本地路径上的文件是否存在、sha256 是否与上表一致；能读文件就直接读全文再判定。
2) 下面的摘要是定位用的，可能被截断：截断不算缺项，但摘要里没出现的东西也不许当成"已具备"。
3) 指纹与文件不符、文件缺失、账本不完整，一律按证据不可信处理。

交付物（截断展示，仅供定位）：
{outputs}

复审要求：
1) 逐条比对交付物与「验收标准」，有缺项、编造、与输入矛盾 → 判 REJECT。
2) 不要臆测未展示的内容；证据不足按 REJECT 处理（不确定不等于通过）。
3) 字数、条数、编号、金额一律自己复算，不采信执行者自报的数字；复核结论只认你自己算出来的。
4) 同一批事实、同一套标准：上次判过的写法这次不能临时改严或放宽；要改判必须写明「与上次判定的差异及依据」。
5) 只输出一行 JSON，不要解释文字、不要代码块：
{{"verdict":"PASS|REJECT","reasons":["..."],"checked":["..."]}}
6) 禁止以"无法证明没发生"单独作为 REJECT 理由。部署、解析、登录服务器这类厂外禁止项，
   以证据目录里的 NOT_RUN 声明 + 未发现部署产物为准；只有找到正向证据（如线上可访问、
   解析记录被改、服务器上有改动痕迹）才判违约。只读探测（查解析结果、看端口、看仓库状态）
   不等于执行了该操作，两者要分开写。"""


def _outputs_brief(task: dict, at: dict, limit: int = 2500) -> str:
    """把交付物做成复审可读的摘要（大文件截断，二进制跳过）。"""
    parts = []
    for path in (at.get("output_files") or []):
        p = Path(path)
        if not p.is_file():
            parts.append(f"[{p.name}] 缺失")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            parts.append(f"[{p.name}] 非文本，{p.stat().st_size} 字节")
            continue
        clipped = text if len(text) <= limit else text[:limit] + f"\n…（截断，共 {len(text)} 字）"
        parts.append(f"[{p.name}]\n{clipped}")
    return "\n\n".join(parts) or "（无交付物）"


def apply_review(con, task: dict, verdict: str, reasons: list[str], reviewer: str,
                 reviewer_model: str | None = None) -> None:
    verdict = verdict.upper()
    if verdict not in ("PASS", "REJECT"):
        raise SystemExit(f"[ERR] 复审结论只能是 PASS/REJECT，收到 {verdict!r}")
    at = get_attempt(con, task["task_id"])
    con.execute("UPDATE tasks SET review_verdict=?, review_by=?, review_at=?, updated_at=? WHERE task_id=?",
                (verdict, reviewer, now(), now(), task["task_id"]))
    record_event(con, task["task_id"], at["attempt_id"], "COMPLETED", f"REVIEW_{verdict}",
                 f"reviewer:{reviewer}" + (f"({reviewer_model})" if reviewer_model else ""),
                 "; ".join(reasons)[:600])
    con.commit()
    if verdict == "REJECT":
        # 复审驳回 = 卡在闸门，不是完成；落到 FAILED 才能按状态机重做（COMPLETED→FAILED 合法）
        set_status(con, task["task_id"], "FAILED", f"reviewer:{reviewer}",
                   "review REJECT: " + "; ".join(reasons)[:200])


def _review_local(con, task: dict, at: dict, ev: Path, prompt_text: str, prints: list[dict], args) -> int:
    """本机直连复审：没有 MCP 令牌时，用另一家族的 API 直接判。证据与通道都如实标注。"""
    import executor_deepseek as ex
    model = args.local_model or "deepseek-flash"
    old = ex.MODEL
    ex.MODEL = model
    try:
        data, text, finish = ex.call_api(prompt_text, ex.api_key())
    finally:
        ex.MODEL = old
    (ev / "review_local_raw.txt").write_text(text, encoding="utf-8")
    verdict_obj = _parse_json_block(text)
    verdict = str(verdict_obj.get("verdict", "")).upper()
    reasons = verdict_obj.get("reasons") or []
    if isinstance(reasons, str):
        reasons = [reasons]
    review = {
        "task_id": task["task_id"], "attempt_id": at["attempt_id"],
        "reviewer": args.reviewer, "reviewer_model": data.get("model") or model,
        "verdict": verdict, "reasons": reasons, "checked": verdict_obj.get("checked") or [],
        "channel": "local-api", "endpoint": ex.API, "response_id": data.get("id"),
        "finish_reason": finish, "prompt_sha256": sha256_file(ev / "mcp" / "review_prompt.txt"),
        "reviewed_files": prints, "reviewed_at": now(),
    }
    write_json(ev / "review.json", review)
    ledger_append(task["task_id"], at["attempt_id"], "review_reply", f"reviewer:{args.reviewer}",
                  {"verdict": verdict, "reasons": reasons, "channel": "local-api",
                   "reviewer_model": review["reviewer_model"],
                   "review_sha256": sha256_file(ev / "review.json")})
    apply_review(con, task, verdict, reasons, args.reviewer, review["reviewer_model"])
    print(f"[{'OK' if verdict == 'PASS' else 'REJECT'}] {task['task_id']} 复审 {verdict} "
          f"by={args.reviewer}（本机直连 {review['reviewer_model']}）理由 {len(reasons)} 条")
    return 0 if verdict == "PASS" else 1


def _inline_files(paths: list[str], per_file: int = 20000) -> str:
    """把文件全文内联进提示词：本机直连复审没有文件系统，只能靠原文判。"""
    parts = []
    for raw in paths:
        p = Path(raw)
        if not p.is_file():
            parts.append(f"[{p.name}] 缺失（{p}）")
            continue
        data = p.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            parts.append(f"[{p.name}] 非文本，{len(data)} 字节，sha256 {sha256_file(p)}")
            continue
        if len(text) > per_file:
            text = text[:per_file] + f"\n…（截断，原文共 {len(text)} 字）"
        parts.append(f"--- {p.name} ｜ {len(data)} 字节 ｜ sha256 {sha256_file(p)} ---\n{text}")
    return "\n\n".join(parts) or "（无）"


def _checks_notes(task: dict, ev: Path) -> list[str]:
    """给复审提示词附机器核验结果；这里只读文件，不改账本。"""
    scratch: list[str] = []
    return run_checks(task, ev, scratch)


def _local_review_prompt(task: dict, at: dict, args, ev: Path | None = None) -> str:
    criteria = "\n".join(f"- {c}" for c in (task.get("acceptance_criteria") or []))
    forbid = (task.get("forbidden_scope") or {}).get("notes") or "（按验收标准边界）"
    machine = "\n".join(f"- {n}" for n in (_checks_notes(task, ev) if ev else [])) \
        or "（本单未配置机器核验项）"
    return f"""【本机直连复审】{task['task_id']} / {at['attempt_id']}
你只做复审：不执行任务、不改写产物、不调用其他工具。你无法访问文件系统，判定只依据下面内联的原文。

原始目标：{task['title']}
验收标准：
{criteria}
明确不做的事：{forbid}

事实源（原文内联，逐字核对用）：
{_inline_files(task.get('input_files') or [])}

交付物（原文内联）：
{_inline_files(at.get('output_files') or [])}

机器核验结果（taskctl 直接读文件计算，已入证据。这部分不是给你复算的）：
{machine}

判定规则：
1) 字数、条数、标签数、地址/电话/商品名是否逐字出现、有没有价格数字——一律以上面的机器核验结果为准。不得自行复算字数，不得以字数超限/不足驳回，也不得推翻机器已判过的项。
2) 你只判机器判不了的三类：a) 某句能否在事实源里找到依据；b) 主观承诺或夸大（如「不费事」「更稳妥」「最好」）；c) 与事实源直接矛盾。
3) 同一批事实同一套标准，不临时加严或放宽；新增判据必须写明对应验收标准的哪一条。
4) 机器核验已判 FAIL 的项，直接 REJECT 并引用机器结论，不要另算。

只输出一行 JSON，不要解释、不要代码块：
{{"verdict":"PASS|REJECT","reasons":["..."],"checked":["..."]}}"""


def cmd_review(args) -> int:
    """闸门6：把交付物交给另一个模型签字（默认群内 MiniMax 审查 Bot）。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] != "COMPLETED":
        raise SystemExit(f"[ERR] 只有 COMPLETED 才能复审，当前 {task['execution_status']}")
    if is_light(task):
        raise SystemExit("[ERR] 轻活单不走复审（complete 时已直接 VERIFIED）；要复审请建 standard 单")
    at = get_attempt(con, args.task_id)
    ev = Path(at.get("evidence_dir") or evidence_dir(task["task_id"], at["attempt_id"]))
    mcp_dir = ev / "mcp"
    mcp_dir.mkdir(parents=True, exist_ok=True)

    # 派发前两道门：账本完整、交付物与登记指纹一致。任一不过就不发，避免拿错版本去复审。
    probs = ledger_problems(task["task_id"], at["attempt_id"])
    if probs:
        raise SystemExit("[ERR] 账本不完整，复审不派发：\n" + "\n".join(f"  - {p}" for p in probs))
    prints = deliverables_fingerprint(at.get("output_files") or [])
    for f in prints:
        if f.get("missing"):
            raise SystemExit(f"[ERR] 交付物缺失，复审不派发: {f['path']}")
        expect = (at.get("output_hashes") or {}).get(f["path"])
        if expect and f["sha256"] != expect:
            raise SystemExit(f"[ERR] 交付物与登记指纹不符（可能被人改过），复审不派发: {f['path']}")
    ledger_append(task["task_id"], at["attempt_id"], "review_dispatch", f"reviewer:{args.reviewer}",
                  {"files": prints, "bot": args.bot, "group": args.group, "reviewer": args.reviewer})

    forbid = (task.get("forbidden_scope") or {})
    if getattr(args, "local", False):
        text = _local_review_prompt(task, at, args, ev)
    else:
        text = REVIEW_PROMPT.format(
            task_id=task["task_id"], attempt=at["attempt_id"], reviewer=args.reviewer,
            project=task["project_id"],
            title=task["title"], criteria="\n".join(f"- {c}" for c in (task.get("acceptance_criteria") or [])),
            forbidden=(forbid.get("notes") or "（工单未写，按验收标准边界）"),
            fingerprint=fingerprint_block(prints),
            outputs=_outputs_brief(task, at),
        )
    (mcp_dir / "review_prompt.txt").write_text(text, encoding="utf-8")
    ledger_append(task["task_id"], at["attempt_id"], "review_prompt", "taskctl",
                  {"prompt_sha256": sha256_file(mcp_dir / "review_prompt.txt"),
                   "chars": len(text)})
    if getattr(args, "local", False):
        return _review_local(con, task, at, ev, text, prints, args)
    import mcp_client as mc
    fp = mc.token_fp()
    sent_at = now()
    try:
        if args.bot:
            payload, raw = mc.tool_text("send_to_bot", {"bot": args.bot, "text": text})
        else:
            payload, raw = mc.tool_text("send_to_group", {"group": args.group, "text": text})
    except mc.McpError as exc:
        raise SystemExit(f"[ERR] 复审派发失败: {exc}")
    write_json(mcp_dir / "review_send.json",
               {"sent_at": sent_at, "payload": payload, "raw": raw, "token_fp": fp, "endpoint": mc.ENDPOINT})
    after = int(payload.get("after") or int(time.time() * 1000))

    reply = None
    target = {"bot": args.bot} if args.bot else {"group": args.group}
    for i in range(1, args.polls + 1):
        # 群里不要用 wait_for_reply：它对 room 的 working 判定不准，Bot 还在跑时会立刻返回 done=True，
        # 于是第一轮就判"没回话"。改成读 read_chat，按 kind=bot 且时间晚于发送时刻过滤，稳定。
        try:
            wp, wraw = mc.tool_text("read_chat", target)
        except mc.McpError as exc:
            raise SystemExit(f"[ERR] 等待复审回执失败: {exc}")
        write_json(mcp_dir / f"review_read_{i}.json", {"payload": wp, "raw": wraw})
        candidates = [m for m in (wp.get("messages") or [])
                      if m.get("kind") == "bot" and (m.get("time") or 0) >= after]
        if candidates:
            picked = [m for m in candidates if m.get("from") == args.reviewer] or candidates
            reply = picked[-1]
            break
        time.sleep(min(args.wait, 15))

    if reply is None:
        record_event(con, task["task_id"], at["attempt_id"], "COMPLETED", "REVIEW_NO_REPLY",
                     f"reviewer:{args.reviewer}", f"{args.polls} 轮未收到复审回复")
        con.commit()
        print(f"[FAIL] {args.task_id} 未收到复审回复（证据 {mcp_dir}）")
        return 2

    try:
        verdict_obj = _parse_json_block(reply.get("text", ""))
    except Exception as exc:  # noqa: BLE001
        record_event(con, task["task_id"], at["attempt_id"], "COMPLETED", "REVIEW_INVALID",
                     f"reviewer:{reply.get('from')}", f"复审回复不是 JSON: {exc}")
        con.commit()
        print(f"[FAIL] 复审回复不是 JSON: {exc}")
        return 2

    verdict = str(verdict_obj.get("verdict", "")).upper()
    reasons = verdict_obj.get("reasons") or []
    if isinstance(reasons, str):
        reasons = [reasons]
    review = {
        "task_id": task["task_id"], "attempt_id": at["attempt_id"],
        "reviewer": reply.get("from") or args.reviewer, "reviewer_model": args.model,
        "verdict": verdict, "reasons": reasons, "checked": verdict_obj.get("checked") or [],
        "raw_reply": reply.get("text", ""), "sent_at": sent_at,
        "reply_at": datetime.fromtimestamp((reply.get("time") or 0) / 1000).astimezone().isoformat(timespec="seconds"),
        "endpoint": mc.ENDPOINT, "token_fp": fp, "prompt_sha256": sha256_file(mcp_dir / "review_prompt.txt"),
        "reviewed_files": prints,
    }
    write_json(ev / "review.json", review)
    ledger_append(task["task_id"], at["attempt_id"], "review_reply", f"reviewer:{review['reviewer']}",
                  {"verdict": verdict, "reasons": reasons, "checked": review["checked"],
                   "review_sha256": sha256_file(ev / "review.json"), "reply_at": review["reply_at"]})
    apply_review(con, task, verdict, reasons, review["reviewer"], args.model)
    print(f"[{'OK' if verdict == 'PASS' else 'REJECT'}] {args.task_id} 复审 {verdict} "
          f"by={review['reviewer']} 理由 {len(reasons)} 条")
    return 0 if verdict == "PASS" else 1


def _verify_review(con, task: dict, ev: Path, result: dict, problems: list[str]) -> None:
    if not task.get("review_required"):
        return
    rp = ev / "review.json"
    if not rp.is_file():
        problems.append("需独立复审但缺 review.json（先 taskctl review）")
        return
    review = json.loads(rp.read_text(encoding="utf-8"))
    if review.get("verdict") != "PASS":
        problems.append(f"独立复审未通过: {review.get('verdict')}")
    if review.get("reviewer") in (None, "", task.get("assigned_agent")):
        problems.append("复审者与执行者相同，等于自审")
    # 复审看到的交付物指纹，必须和此刻磁盘上的一致：复审之后有人改过文件就不算通过
    delivered = review.get("reviewed_files") or []
    for f in delivered:
        p = Path(f.get("path", ""))
        if not p.is_file():
            problems.append(f"复审后交付物被删: {p}")
        elif f.get("sha256") and sha256_file(p) != f["sha256"]:
            problems.append(f"复审后交付物被改动: {p}")
    writer_model = ((result.get("claimed_identity") or {}).get("model")) or ""
    if review.get("reviewer_model") and writer_model and review["reviewer_model"] == writer_model:
        problems.append(f"写审同模型（{writer_model}），不满足换模型复审")


def _dotted(obj, path: str):
    cur = obj
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(path)
    return cur


def _cjk_digits(text: str) -> int:
    """验收口径：汉字 + 数字按位，不含标点、空格、拉丁字母。"""
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff" or ch.isdigit())


def _select_blocks(text: str, spec: dict) -> list[tuple[str, str]]:
    """按 spec.select 从原文切出待计量的块；切不到就返回空，交给调用方报错。"""
    sel = spec.get("select") or {}
    kind = sel.get("kind", "whole")
    if kind == "whole":
        return [("全文", text)]
    if kind == "lines_prefix":
        prefix = sel.get("prefix", "")
        body = "\n".join(l[len(prefix):] for l in text.splitlines() if l.startswith(prefix))
        return [(f"以「{prefix}」开头的行", body)] if body else []
    if kind == "section_between":
        start, end = sel.get("start", ""), sel.get("end", "")
        i = text.find(start)
        if i < 0:
            return []
        i += len(start)
        j = text.find(end, i)
        return [(f"{start}…{end}", text[i:(j if j >= 0 else len(text))])]
    if kind == "blocks_after_heading":
        prefix = sel.get("prefix", "")
        blocks, cur, buf = [], None, []
        for line in text.splitlines():
            s = line.strip()
            if s.startswith(prefix):
                if cur is not None and buf:
                    blocks.append((cur, "\n".join(buf).strip()))
                cur, buf = s, []
            elif cur is not None and s:
                buf.append(s)
            elif cur is not None and not s and buf:
                blocks.append((cur, "\n".join(buf).strip()))
                cur, buf = None, []
        if cur is not None and buf:
            blocks.append((cur, "\n".join(buf).strip()))
        return blocks
    return []


def _resolve_check_file(ev: Path, name: str, registered: set[str] | None = None) -> Path:
    """验收项里的文件名先按 attempt 根目录找；直连执行器把产物写在 work/ 下时，
    允许落到账本已登记（且已核过哈希）的路径上，其余一概不认。"""
    f = ev / name
    if not name or f.is_file():
        return f
    for p in (registered or ()):
        cand = Path(p)
        if cand.name == Path(name).name and cand.is_file():
            return cand
    return f


def run_checks(task: dict, ev: Path, problems: list[str],
               registered: set[str] | None = None) -> list[str]:
    """跑机器可判定的验收项；返回逐项结论（供复审提示词引用，避免让模型复算）。"""
    notes: list[str] = []
    for spec in (task.get("checks") or []):
        kind = spec.get("type")
        f = _resolve_check_file(ev, spec.get("file", ""), registered)
        if kind == "file_exists":
            if not f.is_file():
                problems.append(f"check({spec.get('file')}) 文件不存在")
                notes.append(f"FAIL 文件存在 {spec.get('file')}")
            else:
                notes.append(f"PASS 文件存在 {spec.get('file')}")
            continue
        if not f.is_file():
            problems.append(f"check 找不到文件 {spec.get('file')}")
            notes.append(f"FAIL 文件存在 {spec.get('file')}")
            continue
        if kind in ("char_count", "require_literal", "forbidden_pattern"):
            try:
                text = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                problems.append(f"check({spec.get('file')}) 不是可读文本")
                notes.append(f"FAIL 可读文本 {spec.get('file')}")
                continue
            if kind == "char_count":
                blocks = _select_blocks(text, spec)
                if not blocks:
                    problems.append(f"check({spec.get('file')}) 按 select 切不到正文")
                    notes.append(f"FAIL 切正文 {spec.get('file')}")
                    continue
                lo, hi = spec.get("min"), spec.get("max")
                for label, body in blocks:
                    n = _cjk_digits(body)
                    ok = (lo is None or n >= lo) and (hi is None or n <= hi)
                    span = f"{'' if lo is None else lo}–{'' if hi is None else hi}"
                    if ok:
                        notes.append(f"PASS 字数 {spec.get('file')} {label} = {n} 字（要求 {span}）")
                    else:
                        problems.append(f"check({spec.get('file')}) {label} 字数 {n}，要求 {span}")
                        notes.append(f"FAIL 字数 {spec.get('file')} {label} = {n} 字（要求 {span}）")
                continue
            if kind == "require_literal":
                for value in spec.get("values", []):
                    if value in text:
                        notes.append(f"PASS 原文出现「{value}」于 {spec.get('file')}")
                    else:
                        problems.append(f"check({spec.get('file')}) 缺原文「{value}」")
                        notes.append(f"FAIL 原文缺失「{value}」于 {spec.get('file')}")
                continue
            if kind == "forbidden_pattern":
                hit = False
                for pat in spec.get("patterns", []):
                    if re.search(pat, text):
                        problems.append(f"check({spec.get('file')}) 命中禁区 /{pat}/")
                        notes.append(f"FAIL 命中禁区 /{pat}/ 于 {spec.get('file')}")
                        hit = True
                if not hit:
                    notes.append(f"PASS 无禁区命中 {spec.get('file')}")
                continue
        if kind in ("json_equals", "json_has_keys"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                problems.append(f"check({spec.get('file')}) 不是合法 JSON")
                continue
            if kind == "json_has_keys":
                for key in spec.get("keys", []):
                    try:
                        _dotted(data, key)
                    except (KeyError, IndexError, ValueError):
                        problems.append(f"check 缺字段 {key}")
            else:
                try:
                    actual = _dotted(data, spec["field"])
                except (KeyError, IndexError, ValueError):
                    problems.append(f"check 缺字段 {spec['field']}")
                    continue
                exp = spec.get("value")
                tol = float(spec.get("tolerance") or 0)
                if isinstance(exp, (int, float)) and isinstance(actual, (int, float)) \
                        and not isinstance(actual, bool):
                    ok = abs(float(actual) - float(exp)) <= max(tol, 1e-9)
                else:
                    ok = actual == exp
                if not ok:
                    problems.append(f"check 不满足 {spec['field']}={actual!r}，期望 {exp!r}")
                    notes.append(f"FAIL {spec['field']}={actual!r}，期望 {exp!r}")
    return notes


def cmd_verify(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    integrated_check(con, task, args)
    if task["execution_status"] != "COMPLETED":
        raise SystemExit(f"[ERR] 只有 COMPLETED 才能 verify，当前 {task['execution_status']}")
    at = get_attempt(con, args.task_id)
    ev = Path(at.get("evidence_dir") or evidence_dir(task["task_id"], at["attempt_id"]))
    problems: list[str] = []

    recs = ledger_read(task["task_id"], at["attempt_id"], ev / LEDGER_NAME)
    attached = [r for r in recs if r.get("event") in ("attached", "imported")
                and (r.get("data") or {}).get("files")]
    imported_mode = bool(attached) and not (ev / "result.json").is_file()
    if imported_mode:
        print("[INFO] 补档单：按 imported 口径核验（不要求 pid/console.log，改查来源与副本指纹）")

    if not imported_mode:
        if (at.get("exit_code") or 0) != 0:
            problems.append(f"exit_code={at.get('exit_code')}")
    for path, expect in (at.get("output_hashes") or {}).items():
        p = Path(path)
        if not p.is_file():
            problems.append(f"交付物缺失 {p}")
        elif sha256_file(p) != expect:
            problems.append(f"交付物哈希不符 {p}")
    for path, expect in (task.get("input_hashes") or {}).items():
        p = Path(path)
        if not p.is_file():
            problems.append(f"输入缺失 {p}")
        elif sha256_file(p) != expect:
            problems.append(f"输入已被改动 {p}")
    if imported_mode:
        copies: dict[str, dict] = {}
        for rec in attached:
            for f in (rec.get("data") or {}).get("files") or []:
                if f.get("copy"):
                    copies[f["copy"]] = f
        outputs = at.get("output_files") or []
        if not copies:
            problems.append("补档事件里没有登记文件")
        for path in outputs:
            if path not in copies:
                problems.append(f"补档证据缺登记: {path}")
        for copy, f in copies.items():
            p = Path(copy)
            if not p.is_file():
                problems.append(f"补档副本缺失: {copy}")
                continue
            actual = sha256_file(p)
            if f.get("sha256") and actual != f["sha256"]:
                problems.append(f"补档副本被改动: {copy}")
            if f.get("origin_sha256") and f.get("sha256") and f["origin_sha256"] != f["sha256"]:
                problems.append(f"补档来源与副本指纹不一致: {copy}")
            if not f.get("origin"):
                problems.append(f"补档缺来源路径: {copy}")
    else:
        obs = at.get("observed_identity") or {}
        for key in ("pid", "machine_fp", "collected_at"):
            if not obs.get(key):
                problems.append(f"observed_identity 缺 {key}")
    if not task.get("acceptance_criteria"):
        problems.append("验收标准为空")
    if imported_mode:
        result = {}
        source = "imported"
    else:
        result = json.loads((ev / "result.json").read_text(encoding="utf-8")) \
            if (ev / "result.json").is_file() else {}
        source = result.get("source")
        need = ("request.json", "reply.txt", "result.json") if source == "mcp-relay" \
            else ("request.json", "console.log", "result.json")
        for name in need:
            if not (ev / name).is_file():
                problems.append(f"证据缺失 {name}")
        if source not in ("executor-emitted", "mcp-relay"):
            problems.append(f"回执来源不可用于自动核验: {source}")
    # 账本必须完整，且账本里登记的交付物指纹与此刻磁盘一致（防止核验前被换文件）
    if ledger_seed_if_missing(task["task_id"], at["attempt_id"], at, ev / LEDGER_NAME):
        print("[WARN] 该 attempt 早于账本机制，已按现有证据补一条 imported 记录")
    problems += ledger_file_problems(ev / LEDGER_NAME)
    for rec in ledger_read(task["task_id"], at["attempt_id"], ev / LEDGER_NAME):
        if rec.get("event") != "deliverables":
            continue
        for f in (rec.get("data") or {}).get("files") or []:
            p = Path(f.get("path", ""))
            if not p.is_file():
                problems.append(f"记账交付物缺失: {p}")
            elif f.get("sha256") and sha256_file(p) != f["sha256"]:
                problems.append(f"记账交付物被改动: {p}")
    if source == "mcp-relay":
        tr = result.get("transport") or {}
        for key in ("endpoint", "token_fp", "evidence_dir", "sent_at", "reply_at"):
            if not tr.get(key):
                problems.append(f"mcp-relay 缺 transport.{key}")
        for name in ("mcp/prompt.txt", "mcp/send.json", "relay.json"):
            if not (ev / name).is_file():
                problems.append(f"传输证据缺失 {name}")
    run_checks(task, ev, problems,
               registered={str(Path(p)) for p in (at.get("output_hashes") or {})})
    _verify_review(con, task, ev, result, problems)

    if problems:
        record_event(con, args.task_id, at["attempt_id"], "COMPLETED", "VERIFY_FAILED", "verifier", "; ".join(problems))
        con.commit()
        print("[FAIL] 核验未通过：")
        for p in problems:
            print(f"  - {p}")
        return 1

    con.execute("UPDATE tasks SET updated_at=? WHERE task_id=?", (now(), args.task_id))
    set_status(con, args.task_id, "VERIFIED", "verifier", "7 项核验通过")
    print(f"[OK] {args.task_id} -> VERIFIED（7 项通过）")
    return 0


def expire_stale(con: sqlite3.Connection) -> int:
    """把所有已过期的 pending 统一刷成 expired，保证列表与 approve 判定一致。"""
    cur = con.execute(
        "UPDATE approval_requests SET status='expired' "
        "WHERE status='pending' AND expires_at IS NOT NULL AND expires_at < ?",
        (now(),))
    if cur.rowcount:
        con.commit()
    return cur.rowcount


def approval_pending(con: sqlite3.Connection, task_id: str) -> dict | None:
    """该单最新的审批请求；已过期的当场标记为 expired（不再悬挂）。"""
    row = con.execute("SELECT * FROM approval_requests WHERE task_id=? AND status IN ('pending','expired') "
                      "ORDER BY requested_at DESC LIMIT 1", (task_id,)).fetchone()
    if row is None:
        return None
    req = dict(row)
    if req["status"] == "pending" and req.get("expires_at") and now() > req["expires_at"]:
        con.execute("UPDATE approval_requests SET status='expired' WHERE id=?", (req["id"],))
        con.commit()
        req["status"] = "expired"
    return req


def cmd_request_approval(args) -> int:
    """开一张审批单：有 id、有有效期，过期就作废，不永久悬挂。"""
    con = connect(args.db)
    init_db(con)
    task = get_task(con, args.task_id)
    if task["execution_status"] not in ("COMPLETED", "VERIFIED"):
        raise SystemExit(f"[ERR] 只有 COMPLETED/VERIFIED 才需要 Owner 审批，当前 {task['execution_status']}")
    existing = approval_pending(con, args.task_id)
    if existing is not None and existing["status"] == "pending":
        raise SystemExit(f"[ERR] 已有待审批 {existing['id']}（到 {existing['expires_at']}），先答它")
    rid = "APR-" + hashlib.sha1(f"{args.task_id}{now()}".encode()).hexdigest()[:8].upper()
    expires = (datetime.now().astimezone() + timedelta(hours=args.ttl_hours)).isoformat(timespec="seconds")
    con.execute("INSERT INTO approval_requests(id,task_id,requested_at,expires_at,status,note) "
                "VALUES(?,?,?,?,?,?)", (rid, args.task_id, now(), expires, "pending", args.note or ""))
    con.commit()
    ledger_append(args.task_id, task["attempt_id"], "approval_request", "taskctl",
                  {"approval_id": rid, "expires_at": expires, "note": args.note or ""})
    print(f"[OK] 审批请求 {rid} 报给 Owner，有效期到 {expires}")
    return 0


def cmd_approvals(args) -> int:
    con = connect(args.db)
    init_db(con)
    expire_stale(con)
    if args.task:
        rows = con.execute("SELECT * FROM approval_requests WHERE task_id=? ORDER BY requested_at DESC",
                           (args.task,)).fetchall()
    else:
        rows = con.execute("SELECT * FROM approval_requests ORDER BY requested_at DESC LIMIT 50").fetchall()
    if not rows:
        print("[OK] 没有待审批请求")
        return 0
    icons = {"pending": "⏳", "answered": "✅", "expired": "⌛", "cancelled": "⛔"}
    print(f"{'审批单':<14}{'TASK':<22}{'状态':<10}{'到期':<28}备注")
    for r in rows:
        print(f"{r['id']:<14}{r['task_id']:<22}{icons.get(r['status'], '·')}{r['status']:<8}"
              f"{r['expires_at']:<28}{r['note'] or ''}")
    return 0


def build_approval_bundle(con: sqlite3.Connection, task: dict, by: str, note: str) -> dict:
    """签收时冻结整包：交付物、标准、复审、核验，一个哈希封住。

    只读不算数——文件在这儿就复算一次 sha256，和执行器自报值并列记录，
    免得「签的是自报值、盘上早换了」。
    """
    ev = evidence_dir(task["task_id"], task["attempt_id"])
    attempt = get_attempt(con, task["task_id"], task["attempt_id"])
    outs = [str(p) for p in (attempt.get("output_files") or [])]
    raw_hashes = attempt.get("output_hashes") or {}
    if isinstance(raw_hashes, dict):
        declared = {str(k): str(v).lower() for k, v in raw_hashes.items()}
    else:
        declared = {p: str(h).lower() for p, h in zip(outs, raw_hashes)}

    files = []
    seen = set()
    for key in outs:
        if key in seen:
            continue
        seen.add(key)
        f = Path(key)
        if f.is_file():
            got = sha256_file(f)
            files.append({"path": key, "bytes": f.stat().st_size, "sha256": got,
                          "declared_sha256": declared.get(key),
                          "agree": declared.get(key) in (None, got.lower())})
        else:
            files.append({"path": key, "bytes": None, "sha256": None,
                          "declared_sha256": declared.get(key), "agree": False,
                          "missing": True})

    verify = None
    vp = ev / "verify.json"
    if vp.is_file():
        try:
            verify = json.loads(vp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            verify = None

    bundle = {
        "task_id": task["task_id"],
        "attempt_id": task["attempt_id"],
        "project_id": task["project_id"],
        "title": task.get("title"),
        "executor": task.get("executor"),
        "agent": task.get("assigned_agent"),
        "prd_version": task.get("prd_version"),
        "prd_hash": task.get("prd_hash"),
        "acceptance_criteria": task.get("acceptance_criteria") or [],
        "checks": task.get("checks") or [],
        "deliverables": files,
        "review": {"verdict": task.get("review_verdict"), "by": task.get("review_by"),
                   "at": task.get("review_at")},
        "verification": verify,
        "approved_by": by,
        "approved_at": now(),
        "note": note,
        "schema": "guli-approval-bundle/1",
    }
    canonical = json.dumps(bundle, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    bundle["bundle_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    write_json(ev / "approval_bundle.json", bundle)
    return bundle


def cmd_approve(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if args.by != OWNER_ID:
        raise SystemExit(f"[ERR] 验收权只属于 Owner({OWNER_ID})，当前 --by={args.by}")
    if task["execution_status"] != "VERIFIED":
        raise SystemExit(f"[ERR] 只有 VERIFIED 才能审批，当前 {task['execution_status']}")
    if is_light(task):
        raise SystemExit("[ERR] 轻活单不进入 Owner 审批（complete 时已直接 VERIFIED）")
    # 有待审批就按单答：过期报 stale，不静默通过；没有待审批才允许 Owner 直接签
    req = approval_pending(con, args.task_id)
    if req is not None:
        if req["status"] == "expired":
            raise SystemExit(f"[ERR] stale：审批单 {req['id']} 已于 {req['expires_at']} 过期，"
                             "先 request-approval 重新开一张")
        if args.request != req["id"]:
            raise SystemExit(f"[ERR] 这单有未答审批单 {req['id']}，确认就走 approve --request {req['id']}")
        con.execute("UPDATE approval_requests SET status='answered', answered_at=?, answered_by=? WHERE id=?",
                    (now(), args.by, req["id"]))
        ledger_append(args.task_id, task["attempt_id"], "approval_answered", f"owner:{args.by}",
                      {"approval_id": req["id"], "decision": "reject" if args.reject else "approve"})
    elif getattr(args, "request", None):
        raise SystemExit(f"[ERR] 指定的审批单不存在或已过期: {args.request}")
    else:
        # 无待审批单时的 Owner 直签也要入账，否则账本查不到"谁没走单就签了"
        ledger_append(args.task_id, task["attempt_id"], "approval_answered", f"owner:{args.by}",
                      {"approval_id": "direct",
                       "decision": "reject" if args.reject else "approve"})
    decision = "approve" if not args.reject else "reject"
    target = "OWNER_APPROVED" if decision == "approve" else "FAILED"
    bundle = build_approval_bundle(con, task, args.by, args.note or "")
    ledger_append(args.task_id, task["attempt_id"], "approval_bundle",
                  f"owner:{args.by}",
                  {"path": str(evidence_dir(task["task_id"], task["attempt_id"]) /
                               "approval_bundle.json"),
                   "bundle_hash": bundle["bundle_hash"],
                   "files": len(bundle["deliverables"]),
                   "decision": decision})
    con.execute("INSERT OR REPLACE INTO approvals(task_id,decision,by,ts,note) VALUES(?,?,?,?,?)",
                (args.task_id, decision, args.by, now(),
                 (args.note or "") + f"｜bundle={bundle['bundle_hash'][:12]}"))
    con.execute("UPDATE tasks SET approval_status=? WHERE task_id=?",
                ("approved" if decision == "approve" else "rejected", args.task_id))
    set_status(con, args.task_id, target, f"owner:{args.by}", args.note or decision)
    print(f"[OK] {args.task_id} -> {target}（by {args.by}）")
    print(f"[OK] 整包 approval_bundle.json · {len(bundle['deliverables'])} 个交付物 · "
          f"sha256={bundle['bundle_hash']}")
    return 0


def _batch_of(task_id: str) -> str:
    """签收批次：A=本机真实活，B=演示/冒烟，C=补档单；其余归 D。"""
    tid = task_id.upper()
    if tid.startswith(("GULI-LOCAL-", "GULI-BOT-")):
        return "A"
    if tid.startswith(("GULI-AUTOLOOP-", "GULI-CODE-", "GULI-MMX-", "GULI-DEMO-")):
        return "B"
    if tid.startswith("GULI-BRIDGE-"):
        return "C"
    return "D"


def _bundle_state(task: dict) -> dict:
    """读整包复核：哈希自洽、交付物清单、盘上是否还被改过。"""
    ev = evidence_dir(task["task_id"], task["attempt_id"])
    p = ev / "approval_bundle.json"
    if not p.is_file():
        return {"state": "missing"}
    try:
        b = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "broken"}
    stored = b.get("bundle_hash")
    body = {k: v for k, v in b.items() if k != "bundle_hash"}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    calc = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    drift = []
    for d in b.get("deliverables") or []:
        f = Path(d.get("path") or "")
        if not f.is_absolute():
            f = ROOT / f
        if not f.is_file():
            drift.append(f"{d.get('path')}：文件没了")
        elif d.get("sha256") and sha256_file(f).lower() != str(d["sha256"]).lower():
            drift.append(f"{d.get('path')}：盘上已改")
    return {"state": "ok", "hash_ok": bool(stored) and stored == calc,
            "stored": stored, "calc": calc,
            "files": len(b.get("deliverables") or []),
            "agree": sum(1 for d in (b.get("deliverables") or []) if d.get("agree")),
            "drift": drift}


def cmd_signcheck(args) -> int:
    """签收前后复核：交付物指纹、整包哈希、盘上漂移、账本留痕。只读。"""
    con = connect(args.db)
    init_db(con)
    rows = con.execute("SELECT * FROM tasks WHERE execution_status IN ('VERIFIED','OWNER_APPROVED') "
                       "ORDER BY task_id").fetchall()
    out, counts = [], {"可签": 0, "已签齐": 0, "疑点": 0, "轻活": 0, "历史签": 0}
    for r in rows:
        task = row_to_dict(r)
        tid = task["task_id"]
        batch = _batch_of(tid)
        if args.task and tid != args.task:
            continue
        if args.batch != "all" and batch != args.batch:
            continue
        ev = evidence_dir(tid, task["attempt_id"])
        attempt = get_attempt(con, tid, task["attempt_id"])
        outs = [str(p) for p in (attempt.get("output_files") or [])]
        raw = attempt.get("output_hashes") or {}
        declared = ({str(k): str(v).lower() for k, v in raw.items()} if isinstance(raw, dict)
                    else {p: str(h).lower() for p, h in zip(outs, raw)})
        ok_files, bad = 0, []
        for key in outs:
            f = Path(key)
            if not f.is_file():
                f = ROOT / key
            if not f.is_file():
                bad.append(f"{key}：缺")
                continue
            got = sha256_file(f).lower()
            want = declared.get(key)
            if want and want != got:
                bad.append(f"{key}：指纹不符")
            else:
                ok_files += 1
        light = is_light(task)
        has_result = (ev / "result.json").is_file()
        st = task["execution_status"]
        if st == "OWNER_APPROVED":
            bs = _bundle_state(task)
            if bs["state"] == "missing":
                verdict = "历史签（无整包）"
            elif bs["state"] == "broken":
                verdict = "已签·整包坏了"
            elif not bs["hash_ok"]:
                verdict = "已签·哈希不自洽"
            elif bs["drift"]:
                verdict = "已签·盘上已改"
            else:
                verdict = "已签·齐"
            btxt = f"{bs.get('agree', 0)}/{bs.get('files', 0)}"; htxt = "OK" if bs.get("hash_ok") else "NG"
        else:
            bs = {"state": "na", "drift": []}
            if light:
                verdict, btxt, htxt = "轻活·免签", "—", "—"
            elif bad:
                verdict, btxt, htxt = "疑点：" + bad[0].split("：")[-1], "—", "—"
            elif not has_result and not outs:
                verdict, btxt, htxt = "疑点：无产物", "—", "—"
            else:
                verdict, btxt, htxt = "可签", f"{ok_files}/{len(outs)}", "—"
        if verdict == "可签":
            counts["可签"] += 1
        elif verdict == "已签·齐":
            counts["已签齐"] += 1
        elif verdict.startswith("历史签"):
            counts["历史签"] += 1
        elif verdict.startswith("轻活"):
            counts["轻活"] += 1
        else:
            counts["疑点"] += 1
        out.append({"task": tid, "batch": batch, "status": st, "title": task.get("title"),
                    "executor": task.get("executor"), "light": light,
                    "files_ok": ok_files, "files": len(outs), "bad": bad,
                    "result_json": has_result,
                    "review": task.get("review_verdict") or "—",
                    "prd_version": task.get("prd_version"),
                    "bundle": btxt, "bundle_hash_ok": htxt,
                    "drift": bs.get("drift") or [], "verdict": verdict})
    if args.only == "can":
        out = [o for o in out if o["verdict"].startswith("可签")]
    elif args.only == "signed":
        out = [o for o in out if o["verdict"].startswith("已签")]
    if args.json:
        print(json.dumps({"counts": counts, "items": out}, ensure_ascii=False, indent=2))
        return 0
    if not out:
        print("[OK] 没有符合条件的历史单")
        return 0
    print(f"{'批':<3}{'单号':<22}{'状态':<16}{'交付':<8}{'复审':<8}{'整包':<8}{'判定'}")
    for o in out:
        print(f"{o['batch']:<3}{o['task']:<22}{o['status']:<16}"
              f"{o['files_ok']}/{o['files']:<6}{o['review']:<8}{o['bundle']:<8}{o['verdict']}")
        for d in o["drift"]:
            print(f"     ! {d}")
        for d in o["bad"]:
            print(f"     ! {d}")
    print(f"\n可签 {counts['可签']} · 已签齐 {counts['已签齐']} · 历史签(无整包) {counts['历史签']} · "
          f"疑点 {counts['疑点']} · 轻活免签 {counts['轻活']}")
    for b in ("A", "B", "C"):
        n = sum(1 for o in out if o["batch"] == b and o["verdict"] == "可签")
        if n:
            print(f"  批 {b} 待签 {n} 单")
    print("口径：交付=盘上复算指纹对上数/总数；整包=approval_bundle 里 agree 数/交付数；"
          "疑点单先别签，看 ! 行")
    return 0


def cmd_retry(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    reject_retry = task["execution_status"] == "COMPLETED" and task.get("review_verdict") == "REJECT"
    verify_failed = False
    if task["execution_status"] == "COMPLETED" and not reject_retry:
        # 核验失败后状态仍是 COMPLETED，这张单就再也无法重派（BOT-001 卡 9 天的真实原因）。
        # 只认库里确实记过 VERIFY_FAILED；没核验过的 COMPLETED 仍然不给动。
        row = con.execute("SELECT 1 FROM events WHERE task_id=? AND to_status='VERIFY_FAILED' LIMIT 1",
                          (args.task_id,)).fetchone()
        verify_failed = row is not None
    if task["execution_status"] not in ("FAILED", "BLOCKED") and not reject_retry and not verify_failed:
        raise SystemExit(f"[ERR] 只有 FAILED/BLOCKED（或复审 REJECT / 核验失败过的 COMPLETED）可 retry，当前 "
                         f"{task['execution_status']} / review={task.get('review_verdict')}")
    old = task["attempt_id"]
    if task["execution_status"] == "COMPLETED":
        # COMPLETED 不能直接跳 ASSIGNED：先落 FAILED 记清重派原因，再开新 attempt。
        set_status(con, args.task_id, "FAILED", "orchestrator",
                   "核验失败重派" if verify_failed else "复审 REJECT 重派")
    nxt = f"A{int(old[1:]) + 1:02d}"
    if not ATTEMPT_RE.match(nxt):
        raise SystemExit("[ERR] attempt 编号溢出")
    con.execute(
        "INSERT INTO attempts(attempt_id,task_id,parent_attempt,executor,status) VALUES(?,?,?,?,?)",
        (nxt, args.task_id, old, task["executor"], "PENDING"),
    )
    con.execute("UPDATE tasks SET attempt_id=?, review_verdict=NULL, review_by=NULL, "
                "review_at=NULL, updated_at=? WHERE task_id=?",
                (nxt, now(), args.task_id))
    set_status(con, args.task_id, "ASSIGNED", "orchestrator", f"retry from {old}")
    # 新 attempt 只留"这次重试"的信封，不复制上一轮的 request.json：
    # 旧请求里带着当时的 execution_status / review_verdict，抄过来会让复审把历史状态当现状
    # （GULI-GEO-001/A05 就是这样被判"状态口径不一致"的）。
    write_json(evidence_dir(args.task_id, nxt) / "retry.json", {
        "task_id": args.task_id, "attempt_id": nxt, "parent_attempt": old,
        "parent_status": task["execution_status"], "parent_review": task.get("review_verdict"),
        "executor": task["executor"], "prd_version": task.get("prd_version"),
        "prd_hash": task.get("prd_hash"), "unit_id": task.get("unit_id"),
        "note": "retry 信封：只记这次重试的起点，不含上一轮的请求与状态；真正的 request.json 由本次执行写入",
        "at": now(),
    })
    print(f"[OK] {args.task_id} 新建 attempt {nxt}（parent={old}），旧记录保留")
    return 0


def cmd_handoff(args) -> int:
    """记一次「我把东西交给谁、在等谁」。只记账，不催。"""
    con = connect(args.db)
    h = open_handoff(con, args.task_id, args.to, args.reason or "", args.from_agent,
                     args.attempt)
    print(f"[OK] 已记等待：{args.task_id} 等 {h['to_agent']}"
          + (f"｜原因：{h['reason']}" if h["reason"] else ""))
    print(f"     等待号 {h['id']}，handback 时用 --task 结算（不自动催）")
    if args.prompt:
        print()
        print(HANDOFF_PROMPT.format(task_id=args.task_id, attempt=h["attempt_id"],
                                    to=h["to_agent"], frm=args.from_agent,
                                    reason=h["reason"] or "（未写原因）"))
    return 0


def cmd_handback(args) -> int:
    """结算一次等待：谁回来了、结果是什么、等了多久。"""
    con = connect(args.db)
    h = close_handoff(con, args.task_id, args.result, args.note or "", args.actor)
    print(f"[OK] 等待已结：{args.task_id} 等 {h['to_agent']} {_fmt_age(h['waited_minutes'])}"
          f"｜结果 {h['result']}" + (f"｜{h['note']}" if h["note"] else ""))
    return 0


def cmd_fail(args) -> int:
    """失败要分类型：content=活干错了（退回重写）；provider=通道坏了（重试/换通道）。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] not in ("ASSIGNED", "ACCEPTED", "RUNNING"):
        raise SystemExit(f"[ERR] 只有 ASSIGNED/ACCEPTED/RUNNING 可标失败，当前 {task['execution_status']}")
    at = get_attempt(con, args.task_id, args.attempt)
    con.execute("UPDATE attempts SET status='FAILED', failure_reason=?, finished_at=? "
                "WHERE attempt_id=? AND task_id=?",
                (f"{args.kind}: {args.note or ''}".strip(), now(), at["attempt_id"], args.task_id))
    con.commit()
    ledger_append(args.task_id, at["attempt_id"], "failed", "orchestrator",
                  {"kind": args.kind, "note": args.note or ""})
    set_status(con, args.task_id, "FAILED", "orchestrator", f"kind={args.kind}")
    print(f"[OK] {args.task_id}/{at['attempt_id']} -> FAILED（kind={args.kind}）")
    if args.kind == "provider":
        print("     通道类失败：先 retry 或换执行器，不要按内容问题退回重写")
    return 0


def _diff_counts(old: str, new: str) -> dict:
    """按字符比对：只允许删（复核员指定删字），出现新增就不许免复审。"""
    sm = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    added = deleted = 0
    preview: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            deleted += i2 - i1
            added += j2 - j1
            if j2 > j1:
                preview.append(new[j1:j2][:40])
        elif tag == "delete":
            deleted += i2 - i1
        elif tag == "insert":
            added += j2 - j1
            preview.append(new[j1:j2][:40])
    return {"added_chars": added, "deleted_chars": deleted, "added_preview": preview[:5]}


def cmd_seal(args) -> int:
    """定版：从审稿件按字节拷到成品，禁止人肉重抄；免二次复审必须留 diff 凭证。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    attempt = args.attempt or task["attempt_id"]
    src, dst = Path(args.src), Path(args.dst)
    if not src.is_file():
        raise SystemExit(f"[ERR] 审稿件不存在: {src}")
    diff = None
    if args.waive_rereview:
        if not args.prev:
            raise SystemExit("[ERR] --waive-rereview 必须给 --prev（上一稿），否则没有 diff 凭证")
        prev = Path(args.prev)
        if not prev.is_file():
            raise SystemExit(f"[ERR] 上一稿不存在: {prev}")
        if not args.waive_reason:
            raise SystemExit("[ERR] --waive-rereview 必须写 --waive-reason（复核员指定的改动）")
        diff = _diff_counts(prev.read_text(encoding="utf-8"), src.read_text(encoding="utf-8"))
        if diff["added_chars"]:
            raise SystemExit("[ERR] 免二次复审只允许纯删除；本稿新增了字符："
                             + "、".join(diff["added_preview"]))
    prev_sha = sha256_file(dst) if dst.is_file() else None
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    got, want = sha256_file(dst), sha256_file(src)
    if got != want:
        raise SystemExit(f"[ERR] 定版后哈希不一致: {got} != {want}")
    data = {"src": str(src), "dst": str(dst), "sha256": got, "bytes": dst.stat().st_size,
            "prev_sha256": prev_sha}
    if diff:
        data["diff"] = diff
        data["waive_reason"] = args.waive_reason
    ledger_append(args.task_id, attempt, "sealed", "主脑", data)
    if args.register:
        at = get_attempt(con, args.task_id, attempt)
        files = list(at.get("output_files") or [])
        hashes = dict(at.get("output_hashes") or {})
        if str(dst) not in files:
            files.append(str(dst))
        hashes[str(dst)] = got
        con.execute("UPDATE attempts SET output_files=?, output_hashes=? WHERE attempt_id=? AND task_id=?",
                    (json.dumps(files, ensure_ascii=False), json.dumps(hashes, ensure_ascii=False),
                     at["attempt_id"], args.task_id))
        con.commit()
    tag = "（免二次复审，diff 已入账）" if diff else ""
    print(f"[OK] 定版 {dst.name}：{dst.stat().st_size} 字节 / sha256 {got[:12]}…{tag}")
    if diff:
        print(f"     diff：删 {diff['deleted_chars']} 字、增 {diff['added_chars']} 字｜理由：{args.waive_reason}")
    return 0


TREE_SCOPE = ("docs", "data", "sites", "scripts")
TREE_SKIP = {"__pycache__", ".git", "node_modules", "evidence"}


def _db_snapshot(db: Path) -> dict:
    """库结构快照：只看有没有新建表/改表，不看行数变化（行数天天在动）。"""
    if not db.is_file():
        return {"db": str(db), "exists": False}
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = con.execute("SELECT name, sql FROM sqlite_master WHERE type IN ('table','index') "
                           "ORDER BY name").fetchall()
        con.close()
    except sqlite3.Error as exc:
        return {"db": str(db), "exists": True, "error": str(exc)}
    return {
        "db": str(db), "exists": True,
        "sha256": sha256_file(db), "bytes": db.stat().st_size,
        "objects": {name: hashlib.sha256((sql or "").encode("utf-8")).hexdigest()
                    for name, sql in rows},
    }


def _tree_manifest(dirs: tuple[str, ...]) -> dict:
    """扫一遍仓库约定范围，出"路径 → 字节数/哈希"清单。只读，不碰文件。"""
    rows: dict[str, dict] = {}
    for d in dirs:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or TREE_SKIP & set(p.parts):
                continue
            rows[p.relative_to(ROOT).as_posix()] = {
                "bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return rows


def cmd_baseline(args) -> int:
    """执行前拍仓库基线：证明"这轮只动了该动的文件"。必须在 run 之前拍。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    attempt = args.attempt or task["attempt_id"]
    ev = evidence_dir(args.task_id, attempt)
    ev.mkdir(parents=True, exist_ok=True)
    out = ev / "tree_before.json"
    if out.is_file() and not args.force:
        raise SystemExit(f"[ERR] 该 attempt 已有执行前基线：{out}（--force 才覆盖）")
    dirs = tuple(args.dirs or TREE_SCOPE)
    rows = _tree_manifest(dirs)
    payload = {"task_id": args.task_id, "attempt_id": attempt, "scope": list(dirs),
               "captured_at": now(), "status_at_capture": task["execution_status"],
               "files": rows}
    write_json(out, payload)
    dbs = _db_snapshot(Path(args.db) if args.db else DEFAULT_DB)
    write_json(ev / "db_before.json", dbs)
    ledger_append(args.task_id, attempt, "tree_baseline", "taskctl",
                  {"file": str(out), "sha256": sha256_file(out), "scope": list(dirs),
                   "db": str(Path(args.db) if args.db else DEFAULT_DB), "db_objects": len(dbs.get("objects") or {}),
                   "count": len(rows), "status_at_capture": task["execution_status"]})
    print(f"[OK] 执行前基线：{len(rows)} 个文件，范围 {', '.join(dirs)}，状态 {task['execution_status']}")
    print(f"     {out}")
    return 0


def cmd_baseline_diff(args) -> int:
    """执行后对比执行前基线，出"变了哪些文件"的清单（新增/删除/改动）。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    attempt = args.attempt or task["attempt_id"]
    ev = evidence_dir(args.task_id, attempt)
    before_path = ev / "tree_before.json"
    if not before_path.is_file():
        raise SystemExit(f"[ERR] 没有执行前基线：{before_path}（先 taskctl baseline）")
    before = json.loads(before_path.read_text(encoding="utf-8"))
    dirs = tuple(before.get("scope") or TREE_SCOPE)
    after = _tree_manifest(dirs)
    old = before.get("files") or {}
    added = sorted(set(after) - set(old))
    removed = sorted(set(old) - set(after))
    modified = sorted(k for k in set(old) & set(after) if old[k]["sha256"] != after[k]["sha256"])
    payload = {"task_id": args.task_id, "attempt_id": attempt,
               "before_at": before.get("captured_at"), "after_at": now(),
               "scope": list(dirs), "added": added, "removed": removed, "modified": modified,
               "note": args.note or "", "counts": {"before": len(old), "after": len(after)}}
    # 库结构对比：新建表/改表会在这里显形，"没建库"就不再只是一句话
    db_before = ev / "db_before.json"
    if db_before.is_file():
        old_db = json.loads(db_before.read_text(encoding="utf-8"))
        new_db = _db_snapshot(Path(args.db) if args.db else DEFAULT_DB)
        write_json(ev / "db_after.json", new_db)
        o_obj, n_obj = old_db.get("objects") or {}, new_db.get("objects") or {}
        payload["db"] = {
            "before_sha256": old_db.get("sha256"), "after_sha256": new_db.get("sha256"),
            "added_objects": sorted(set(n_obj) - set(o_obj)),
            "removed_objects": sorted(set(o_obj) - set(n_obj)),
            "changed_objects": sorted(k for k in set(o_obj) & set(n_obj) if o_obj[k] != n_obj[k]),
        }
    out = ev / "tree_change.json"
    write_json(out, payload)
    ledger_append(args.task_id, attempt, "tree_change", "taskctl",
                  {"file": str(out), "sha256": sha256_file(out),
                   "added": added, "removed": removed, "modified": modified})
    print(f"[OK] 变更清单：新增 {len(added)}、删除 {len(removed)}、改动 {len(modified)}（基线 {before.get('captured_at')}）")
    if payload.get("db"):
        d = payload["db"]
        print(f"     库结构：新增 {len(d['added_objects'])}、删除 {len(d['removed_objects'])}、"
              f"改表 {len(d['changed_objects'])}")
    for k in added:
        print(f"     + {k}")
    for k in modified:
        print(f"     ~ {k}")
    for k in removed:
        print(f"     - {k}")
    return 0


def cmd_deliverables(args) -> int:
    """把「交付物」与「过程件」分开：只有进了交付清单的文件才进复审指纹表。

    为什么要分：执行器的原始回执、prompt、原始回复是过程件，缺字段属正常；
    契约交付物（如 data/geo/questions.json）才是验收对象。混在一张表里，
    复审只能按最严的一条判，缺 hash 的中间件会把整单拖成 REJECT。
    """
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] not in ("COMPLETED", "VERIFIED"):
        raise SystemExit(f"[ERR] 只有 COMPLETED/VERIFIED 可重定交付清单，当前 {task['execution_status']}")
    at = get_attempt(con, args.task_id, getattr(args, "attempt", None))
    cur = list(at.get("output_files") or [])
    keep, hashes, miss = [], {}, []
    for want in args.files:
        hit = next((p for p in cur if p == want or Path(p).name == Path(want).name), None)
        if not hit or not Path(hit).is_file():
            miss.append(want)
            continue
        keep.append(hit)
        hashes[hit] = sha256_file(Path(hit))
    if miss:
        raise SystemExit(f"[ERR] 不在本 attempt 登记产物里: {miss}")
    dropped = [p for p in cur if p not in keep]
    con.execute("UPDATE attempts SET output_files=?, output_hashes=? WHERE task_id=? AND attempt_id=?",
                (j(keep), j(hashes), args.task_id, at["attempt_id"]))
    con.commit()
    ledger_append(args.task_id, at["attempt_id"], "deliverables_set", "主脑",
                  {"deliverables": keep, "process_only": dropped, "reason": args.reason})
    print(f"[OK] 交付清单 {len(keep)} 个，过程件 {len(dropped)} 个")
    for p in keep:
        print(f"     交付 {Path(p).name}")
    for p in dropped:
        print(f"     过程 {Path(p).name}")
    return 0


def cmd_attach(args) -> int:
    """补档：把外部已完成的成品并入新 attempt，走完合法状态链后再复审。

    --append：单已 COMPLETED 时只追加交付物到指纹表，不改状态、不重走链。
    用在"归位后正式产物要进交付指纹表"的场景，避免为了登记一个副本再开一个 attempt。
    """
    con = connect(args.db)
    task = get_task(con, args.task_id)
    appending = bool(getattr(args, "append", False))
    if task["execution_status"] not in ("ASSIGNED", "ACCEPTED") and not (
            appending and task["execution_status"] in ("COMPLETED", "VERIFIED", "OWNER_APPROVED")):
        raise SystemExit(f"[ERR] 只有 ASSIGNED/ACCEPTED 可补档，当前 {task['execution_status']}"
                         "（先 retry 开新 attempt；只追加交付物用 --append）")
    attempt = args.attempt or task["attempt_id"]
    ev = evidence_dir(args.task_id, attempt)
    out = ev / "out"
    files, hashes, prov = [], {}, []
    for raw in args.files:
        src = Path(raw).resolve()
        if not src.is_file():
            raise SystemExit(f"[ERR] 成品不存在: {src}")
        out.mkdir(parents=True, exist_ok=True)
        dst = out / src.name
        if dst.exists() and not appending:
            raise SystemExit(f"[ERR] 该 attempt 已有同名成品: {dst}"
                             "（--append 可覆盖同一文件并更新指纹）")
        shutil.copyfile(src, dst)
        got = sha256_file(dst)
        files.append(str(dst))
        hashes[str(dst)] = got
        prov.append({"origin": str(src), "origin_sha256": sha256_file(src),
                     "copy": str(dst), "sha256": got})
    if not files:
        raise SystemExit("[ERR] --files 至少给一个")
    if appending:
        at = get_attempt(con, args.task_id, attempt)
        all_files = list(at.get("output_files") or [])
        all_hashes = dict(at.get("output_hashes") or {})
        for p in files:
            if p not in all_files:
                all_files.append(p)
            all_hashes[p] = hashes[p]
        con.execute("UPDATE attempts SET output_files=?, output_hashes=? WHERE task_id=? AND attempt_id=?",
                    (j(all_files), j(all_hashes), args.task_id, attempt))
        con.commit()
        ledger_append(args.task_id, attempt, "attached", "attach",
                      {"files": prov, "channel": "append-deliverable", "append": True,
                       "note": args.note or "追加交付物进指纹表，状态不变"})
        print(f"[OK] {args.task_id}/{attempt} 追加 {len(files)} 个交付物，共 {len(all_files)} 个，状态不变")
        for p in files:
            print(f"     {Path(p).name} ｜ {Path(p).stat().st_size} B ｜ {hashes[p][:12]}…")
        return 0
    con.execute("UPDATE attempts SET output_files=?, output_hashes=?, evidence_dir=?, status='COMPLETED', "
                "finished_at=? WHERE task_id=? AND attempt_id=?",
                (j(files), j(hashes), str(ev), now(), args.task_id, attempt))
    con.commit()
    ledger_append(args.task_id, attempt, "attached", "attach",
                  {"files": prov, "channel": "external-work",
                   "note": args.note or "外部已完成成品补档，本工厂未重复执行"})
    if task["execution_status"] == "ASSIGNED":
        set_status(con, args.task_id, "ACCEPTED", "attach", "补档：接受外部产出")
    set_status(con, args.task_id, "RUNNING", "attach", "补档：登记外部产出，不重复执行")
    set_status(con, args.task_id, "COMPLETED", "attach", f"补档完成，成品 {len(files)} 个")
    print(f"[OK] {args.task_id}/{attempt} 补档完成：{len(files)} 个成品已登记，状态 COMPLETED")
    for p in files:
        print(f"     {Path(p).name} ｜ {Path(p).stat().st_size} B ｜ {hashes[p][:12]}…")
    return 0


def cmd_cancel(args) -> int:
    con = connect(args.db)
    set_status(con, args.task_id, "CANCELLED", "owner", args.note or "cancelled")
    print(f"[OK] {args.task_id} -> CANCELLED")
    return 0


def cmd_adopt(args) -> int:
    """导入协议库建立之前完成的外部任务（只登记事实，不改写其证据，不伪造状态机）。"""
    con = connect(args.db)
    init_db(con)
    if not TASK_ID_RE.match(args.task_id):
        raise SystemExit(f"[ERR] task_id 不合规: {args.task_id}")
    if con.execute("SELECT 1 FROM tasks WHERE task_id=?", (args.task_id,)).fetchone():
        raise SystemExit(f"[ERR] task_id 已存在: {args.task_id}")
    if args.status == "OWNER_APPROVED" and args.approved_by != OWNER_ID:
        raise SystemExit(f"[ERR] 验收权只属于 Owner({OWNER_ID})，当前 --approved-by={args.approved_by}")

    ts = now()
    inputs, hashes = [], {}
    for raw in (args.inputs or []):
        p = Path(raw).resolve()
        if not p.is_file():
            raise SystemExit(f"[ERR] 输入文件不存在: {p}")
        inputs.append(str(p))
        hashes[str(p)] = sha256_file(p)

    # 外部产出补单：把成品拷进证据目录，按字节留存，并记来源（原路径 + 原 sha）
    ev = Path(args.evidence).resolve()
    out_dir = ev / "out"
    out_files, out_hashes, provenance = [], {}, []
    for raw in (args.outputs or []):
        src = Path(raw).resolve()
        if not src.is_file():
            raise SystemExit(f"[ERR] 成品文件不存在: {src}")
        out_dir.mkdir(parents=True, exist_ok=True)
        dst = out_dir / src.name
        if dst.exists():
            raise SystemExit(f"[ERR] 证据目录已有同名文件: {dst}")
        shutil.copyfile(src, dst)
        got = sha256_file(dst)
        out_files.append(str(dst))
        out_hashes[str(dst)] = got
        provenance.append({"origin": str(src), "origin_sha256": sha256_file(src),
                           "copy": str(dst), "sha256": got,
                           "origin_mtime": datetime.fromtimestamp(src.stat().st_mtime).astimezone().isoformat(timespec="seconds")})
    if args.review and not out_files:
        raise SystemExit("[ERR] --review 需要 --outputs：没有交付物无从复审")

    con.execute(
        """INSERT INTO tasks(task_id,project_id,task_type,title,assigned_agent,executor,
        input_files,input_hashes,allowed_scope,forbidden_scope,acceptance_criteria,
        execution_status,approval_status,attempt_id,created_at,updated_at,owner_agent,
        review_required,weight)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (args.task_id, args.project, args.type, args.title, args.agent, args.executor,
         j(inputs), j(hashes), j({"paths": [], "commands": [], "network": False}),
         j({"paths": [], "notes": "imported task: original scope recorded in its own evidence"}),
         j(json.loads(args.criteria) if args.criteria else [args.note or "imported"]),
         args.status, "approved" if args.status == "OWNER_APPROVED" else "none",
         args.attempt, ts, ts, OWNER_ID, 1 if args.review else 0, "standard"),
    )
    con.execute(
        """INSERT INTO attempts(attempt_id,task_id,executor,status,evidence_dir,finished_at,
        output_files,output_hashes)
        VALUES(?,?,?,?,?,?,?,?)""",
        (args.attempt, args.task_id, args.executor,
         "CANCELLED" if args.status == "CANCELLED" else "COMPLETED", str(ev), ts,
         j(out_files), j(out_hashes)),
    )
    if args.status == "OWNER_APPROVED":
        con.execute("INSERT OR REPLACE INTO approvals(task_id,decision,by,ts,note) VALUES(?,?,?,?,?)",
                    (args.task_id, "approve", args.approved_by, ts, args.note or ""))
    record_event(con, args.task_id, args.attempt, None, args.status, f"import:{args.approved_by}",
                 args.note or "adopted from pre-protocol work")
    con.commit()

    ledger_path = ev / LEDGER_NAME
    ledger_append(args.task_id, args.attempt, "imported", f"import:{args.approved_by}",
                  {"status": args.status,
                   "note": (args.note or "adopted from pre-protocol work") +
                   "｜账本为事后补记，不代表当时的真实顺序"}, path=ledger_path)
    if out_files:
        ledger_append(args.task_id, args.attempt, "attached", f"import:{args.approved_by}",
                      {"files": provenance, "channel": "external-work",
                       "note": "外部团队产出，按字节拷入证据；本工厂未重复执行"}, path=ledger_path)
    print(f"[OK] 导入 {args.task_id} attempt={args.attempt} 状态={args.status} 证据={ev}")
    if out_files:
        print(f"     成品 {len(out_files)} 个已入账："
              + "、".join(f"{Path(p).name}({out_hashes[p][:12]})" for p in out_files))
    return 0


def cmd_list(args) -> int:
    con = connect(args.db)
    q = "SELECT task_id,project_id,task_type,assigned_agent,executor,execution_status,approval_status,attempt_id FROM tasks"
    params: tuple = ()
    if args.project:
        q += " WHERE project_id=?"
        params = (args.project,)
    q += " ORDER BY created_at"
    rows = con.execute(q, params).fetchall()
    print(f"{'TASK':28} {'PROJ':18} {'TYPE':9} {'AGENT':12} {'EXEC':9} {'STATUS':16} {'APPR':10} AT")
    for r in rows:
        print(f"{r['task_id']:28} {r['project_id']:18} {r['task_type']:9} "
              f"{(r['assigned_agent'] or '-'):12} {(r['executor'] or '-'):9} "
              f"{r['execution_status']:16} {r['approval_status']:10} {r['attempt_id']}")
    return 0


def cmd_show(args) -> int:
    con = connect(args.db)
    task = get_task(con, args.task_id)
    at = get_attempt(con, args.task_id)
    events = con.execute("SELECT ts,from_status,to_status,actor,note FROM events WHERE task_id=? ORDER BY id",
                         (args.task_id,)).fetchall()
    out = {"task": task, "attempt": at, "events": [dict(e) for e in events]}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def _dur_seconds(a: str, b: str) -> float | None:
    try:
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()
    except Exception:  # noqa: BLE001
        return None


TERMINAL = {"VERIFIED", "OWNER_APPROVED", "CANCELLED"}


def _age_minutes(updated_at: str | None) -> float | None:
    """离开「最后一次有人动它」多少分钟。用于找卡住的单。"""
    secs = _dur_seconds(str(updated_at or ""), now())
    return None if secs is None else secs / 60.0


def _fmt_age(minutes: float | None) -> str:
    if minutes is None:
        return "-"
    if minutes < 60:
        return f"{minutes:.0f}m"
    if minutes < 60 * 24:
        return f"{minutes / 60:.1f}h"
    return f"{minutes / 60 / 24:.1f}d"


def stalled_tasks(con: sqlite3.Connection, rows: list[sqlite3.Row], minutes: float) -> list[tuple[dict, float]]:
    """非终态、且超过 minutes 没人推进的单。"""
    out = []
    for r in rows:
        task = get_task(con, r["task_id"])
        if task["execution_status"] in TERMINAL:
            continue
        age = _age_minutes(task.get("updated_at"))
        if age is not None and age >= minutes:
            out.append((task, age))
    return out


def cmd_idle(args) -> int:
    """卡点巡检：列出停滞超过 N 分钟的单，供定时任务/人盯。停不下来的事不该靠记性。"""
    con = connect(args.db)
    q = "SELECT task_id FROM tasks " + ("" if args.all else "WHERE project_id=? ") + "ORDER BY task_id"
    rows = con.execute(q, () if args.all else (args.project,)).fetchall()
    stalled = stalled_tasks(con, rows, args.minutes)
    waiting = []
    for r in rows:
        task = get_task(con, r["task_id"])
        if task["execution_status"] in TERMINAL:
            continue
        h = current_handoff(con, task["task_id"])
        if not h:
            continue
        w = handoff_minutes(h)
        if w is not None and w >= args.minutes:
            waiting.append((task, h, w))
    if not stalled and not waiting:
        print(f"[OK] 没有停滞超过 {args.minutes:.0f} 分钟的单")
        return 0
    if stalled:
        print(f"[WARN] {len(stalled)} 单停滞超过 {args.minutes:.0f} 分钟：")
        for task, age in stalled:
            print(f"  {STATUS_ICON.get(task['execution_status'], '·')} {task['task_id']} "
                  f"{task['execution_status']} 停滞 {_fmt_age(age)} ｜ 下一步：{NEXT_ACTION.get(task['execution_status'], '?')}")
    if waiting:
        print(f"[WAIT] {len(waiting)} 单在等人（不自动催，只报给你）：")
        for task, h, w in waiting:
            print(f"  · {task['task_id']} 等 {h['to_agent']} 已 {_fmt_age(w)}"
                  + (f"｜原因：{h['reason']}" if h.get("reason") else ""))
    if args.note_ledger:
        for task, age in stalled:
            ledger_append(task["task_id"], task["attempt_id"], "idle_alert", "taskctl",
                          {"stalled_minutes": round(age, 1), "status": task["execution_status"]})
        for task, h, w in waiting:
            ledger_append(task["task_id"], task["attempt_id"], "wait_alert", "taskctl",
                          {"to": h["to_agent"], "handoff_id": h["id"], "waited_minutes": round(w, 1)})
    return 2


SECRET_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9_*.\-]{6,}"), "sk-[hidden]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{8,}"), r"\1[hidden]"),
    (re.compile(r"(?i)((?:token|api_key|apikey|key|secret)=)[^&\s\"']+"), r"\1[hidden]"),
    (re.compile(r"(session-[0-9a-f]{8})-[0-9a-f\-]{8,}"), r"\1-…"),
]


def scrub(text: str) -> str:
    """诊断文本擦敏：密钥、Bearer、URL 里的 key/token、本地绝对路径、Bot 会话 id 后缀。"""
    text = str(text)
    for pattern, repl in SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    for path in (str(ROOT), str(Path.home()), str(EVIDENCE_ROOT)):
        text = text.replace(path, "<path>")
    return text


DIAG_PATH = ROOT / "logs" / "diagnostics.jsonl"
DIAG_KEEP = 200
def diag_append(kind: str, name: str, ok: bool, detail: str) -> None:
    entry = {"ts": now(), "kind": kind, "check": name, "ok": ok, "detail": scrub(detail)[:2000]}
    DIAG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DIAG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    rows = DIAG_PATH.read_text(encoding="utf-8").splitlines()
    if len(rows) > DIAG_KEEP:
        DIAG_PATH.write_text("\n".join(rows[-DIAG_KEEP:]) + "\n", encoding="utf-8")


def cmd_checks(args) -> int:
    """增补机器核验项：原有验收标准不动，新增项逐条写进 tasks.checks 并记事件。"""
    con = connect(args.db)
    task = get_task(con, args.task_id)
    if task["execution_status"] in ("VERIFIED", "OWNER_APPROVED", "CANCELLED"):
        raise SystemExit(f"[ERR] 单已终结（{task['execution_status']}），不再改核验项")
    specs = list(task.get("checks") or [])
    seen = {json.dumps(s, ensure_ascii=False, sort_keys=True) for s in specs}
    added = []
    for raw in args.add:
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"[ERR] --add 不是合法 JSON: {exc}")
        if "type" not in spec or "file" not in spec:
            raise SystemExit("[ERR] --add 必须含 type 与 file")
        key = json.dumps(spec, ensure_ascii=False, sort_keys=True)
        if key in seen:
            continue
        specs.append(spec)
        seen.add(key)
        added.append(spec)
    at = get_attempt(con, args.task_id)
    con.execute("UPDATE tasks SET checks=?, updated_at=? WHERE task_id=?",
                (json.dumps(specs, ensure_ascii=False), now(), args.task_id))
    for spec in added:
        record_event(con, args.task_id, at["attempt_id"], at["status"], "CHECKS_ADDED", "verifier",
                     f"{args.reason} ｜ {json.dumps(spec, ensure_ascii=False)}")
    con.commit()
    print(f"[OK] {args.task_id} 核验项 {len(task.get('checks') or [])} → {len(specs)}，新增 {len(added)} 条")
    return 0


def cmd_doctor(args) -> int:
    """连通性自检：配置好 ≠ 跑得通。严重项全绿才算能干活，输出可直接贴出去（已擦敏）。

    级别：ok / warn（不阻塞，但要知道）/ fail（拦住干活）。
    """
    checks: list[tuple[str, str, str]] = []

    # 1) 库可读可写
    try:
        con = connect(args.db)
        n = con.execute("SELECT COUNT(*) c FROM tasks").fetchone()["c"]
        con.execute("UPDATE tasks SET updated_at=updated_at WHERE task_id=(SELECT task_id FROM tasks LIMIT 1)")
        con.commit()
        checks.append(("数据库", "ok", f"{n} 单，可读可写"))
    except Exception as exc:  # noqa: BLE001
        checks.append(("数据库", "fail", f"{type(exc).__name__}: {exc}"))

    # 2) 执行器脚本在
    missing = [f"{k}({v})" for k, v in EXECUTOR_SCRIPTS.items() if not (ROOT / "scripts" / v).is_file()]
    checks.append(("执行器脚本", "ok" if not missing else "fail",
                   "齐全" if not missing else "缺 " + ", ".join(missing)))

    # 3) 岗位槽位：执行位/复审位各有一个启用的，且写审不同模型
    enabled = [s for s in load_bots()["slots"] if s.get("enabled")]
    execs = [s for s in enabled if s.get("role") == "exec"]
    reviews = [s for s in enabled if s.get("role") == "review"]
    detail = "｜".join(f"{s.get('slot')}={s.get('model')}" for s in enabled) or "没有启用的槽位"
    good = bool(execs) and bool(reviews)
    if good and reviews[0].get("model") == execs[0].get("model"):
        good, detail = False, detail + "；写审同模型"
    checks.append(("岗位槽位", "ok" if good else "fail", detail))

    # 4) 账本完整性（扫全量，只报前几条）
    bad, scanned = [], 0
    if EVIDENCE_ROOT.is_dir():
        for path in EVIDENCE_ROOT.rglob(LEDGER_NAME):
            scanned += 1
            probs = ledger_file_problems(path)
            if probs:
                bad.append(f"{path.parent.name}: {probs[0]}")
    if bad:
        checks.append(("账本", "fail", "；".join(bad[:3])))
    elif scanned == 0:
        checks.append(("账本", "warn", "尚未产生账本（旧 attempt 会在 verify 时补一条 imported）"))
    else:
        checks.append(("账本", "ok", f"扫描 {scanned} 本，全部完整"))

    # 5) MCP 派单通道：token 是按会话注入的，缺了只警告（新 shell/定时任务都能取）
    token = os.environ.get("GULI_MCP_TOKEN", "") or os.environ.get("DSH_SECRET_GULI_MCP_TOKEN", "")
    mcp_json = next((p for p in (ROOT / "mcp.json", Path.home() / ".dsh" / "bot" / "mcp.json")
                     if p.is_file()), None)
    if token and mcp_json:
        checks.append(("MCP 通道", "ok", "token 已注入，mcp.json 在"))
    elif mcp_json:
        checks.append(("MCP 通道", "warn", f"mcp.json 在（{mcp_json.name}），但本 shell 没注入 token"))
    else:
        checks.append(("MCP 通道", "warn", "没找到 mcp.json，token 也未注入；需要派单时才配"))

    icons = {"ok": "✅", "warn": "⚠️ ", "fail": "❌"}
    print(f"== 工厂自检 {now()} ==")
    for name, level, detail in checks:
        print(f"{icons[level]} {name:<8} {detail}")
        diag_append("doctor", name, level != "fail", f"[{level}] {detail}")
    failed = [c for c in checks if c[1] == "fail"]
    warned = [c for c in checks if c[1] == "warn"]
    print(f"\n严重 {len(failed)} 项，警告 {len(warned)} 项"
          + ("" if not failed else f"；先修：{', '.join(c[0] for c in failed)}"))
    print(f"诊断日志：{DIAG_PATH}（已擦敏，可贴出来）")
    return 0 if not failed else 1


# ---------------------------------------------------------------- 全文检索（FTS5 trigram）
# 中文不需要分词：trigram 直接把连续三个字当一个词，短词退 LIKE。
# 索引是派生物，删了重建即可；路径存相对仓库根的路径，换机器也能认。
SEARCH_DB = ROOT / "logs" / "search.db"
SEARCH_EXTS = {".md", ".txt", ".json", ".jsonl", ".log", ".csv", ".py"}
SEARCH_MAX_BYTES = 8 * 1024 * 1024


def _search_roots() -> list[Path]:
    return [p for p in (EVIDENCE_ROOT, ROOT / "docs") if p.is_dir()]


def _search_files() -> list[Path]:
    out: list[Path] = []
    for root in _search_roots():
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in SEARCH_EXTS:
                continue
            try:
                if p.stat().st_size > SEARCH_MAX_BYTES:
                    continue
            except OSError:
                continue
            out.append(p)
    return out


def _search_key(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def search_index(con: sqlite3.Connection, rebuild: bool = False) -> dict:
    if rebuild:
        con.executescript("DROP TABLE IF EXISTS idx; DROP TABLE IF EXISTS files;")
    con.execute("CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, mtime REAL, size INTEGER)")
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS idx USING fts5(path UNINDEXED, body, tokenize='trigram')")
    known = {r[0]: (r[1], r[2]) for r in con.execute("SELECT path, mtime, size FROM files")}
    added = skipped = 0
    for p in _search_files():
        key = _search_key(p)
        st = p.stat()
        if known.get(key) == (st.st_mtime, st.st_size):
            skipped += 1
            continue
        try:
            body = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        con.execute("DELETE FROM idx WHERE path=?", (key,))
        con.execute("INSERT INTO idx(path, body) VALUES(?,?)", (key, body))
        con.execute("INSERT OR REPLACE INTO files(path, mtime, size) VALUES(?,?,?)",
                    (key, st.st_mtime, st.st_size))
        added += 1
    # 已删除的文件从索引里清掉
    alive = {_search_key(p) for p in _search_files()}
    for key in set(known) - alive:
        con.execute("DELETE FROM idx WHERE path=?", (key,))
        con.execute("DELETE FROM files WHERE path=?", (key,))
    con.commit()
    if rebuild:
        # FTS5 刚灌完是碎片化的，先合并段再 VACUUM，否则同样的内容要多占 20%+
        con.execute("INSERT INTO idx(idx) VALUES('optimize')")
        con.commit()
        con.execute("VACUUM")
    return {"added": added, "skipped": skipped}


def search_query(con: sqlite3.Connection, term: str, limit: int) -> list[tuple[str, str]]:
    term = term.strip()
    if not term:
        return []
    like = f"%{term}%"
    try:
        if len(term) >= 3:
            rows = con.execute(
                "SELECT path, snippet(idx, 1, '«', '»', '…', 16) FROM idx "
                "WHERE idx MATCH ? ORDER BY bm25(idx) LIMIT ?", (f'"{term}"', limit)).fetchall()
            if rows:
                return [(r[0], r[1]) for r in rows]
    except sqlite3.OperationalError:
        pass  # FTS 语法/分词不支持，退回 LIKE
    rows = con.execute(
        "SELECT path, substr(body, max(instr(body, ?) - 40, 1), 220) FROM idx "
        "WHERE body LIKE ? LIMIT ?", (term, like, limit)).fetchall()
    return [(r[0], r[1]) for r in rows]


def cmd_search(args) -> int:
    """在自己的证据与文档里找原话：中文不用分词，三个字起就能命中。"""
    SEARCH_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(SEARCH_DB)
    con.row_factory = sqlite3.Row
    try:
        if not args.no_refresh or args.rebuild:
            stats = search_index(con, rebuild=args.rebuild)
            if args.verbose:
                print(f"[索引] 新增/更新 {stats['added']} 个，跳过 {stats['skipped']} 个未变")
        hits = search_query(con, args.query, args.limit)
    finally:
        con.close()
    if not hits:
        print(f"[OK] 没找到「{args.query}」")
        return 0
    print(f"找到 {len(hits)} 处「{args.query}」：")
    for path, snip in hits:
        print(f"\n▸ {path}")
        print("  " + " ".join(str(snip or "").split()))
    return 0


STATUS_ICON = {
    "PENDING": "⏳", "ASSIGNED": "📤", "ACCEPTED": "👌", "RUNNING": "🔧",
    "COMPLETED": "🔍", "VERIFIED": "✅", "OWNER_APPROVED": "🏁",
    "FAILED": "❌", "BLOCKED": "🚧", "CANCELLED": "⛔",
}

NEXT_ACTION = {
    "PENDING": "assign（派人）",
    "ASSIGNED": "run 或 dispatch --bot（派活）",
    "ACCEPTED": "run",
    "RUNNING": "等回执 → complete --relay",
    "COMPLETED": "review（需复审）→ verify",
    "FAILED": "retry（开新 attempt）或换执行器",
    "BLOCKED": "人工看阻塞原因",
    "VERIFIED": "approve（Owner 验收）",
    "OWNER_APPROVED": "归档",
    "CANCELLED": "-",
}


def cmd_board(args) -> int:
    """一屏看项目：每单卡在哪个闸门、下一步该做什么。"""
    con = connect(args.db)
    rows = con.execute(
        "SELECT * FROM tasks " + ("" if args.all else "WHERE project_id=? ") +
        "ORDER BY task_id", () if args.all else (args.project,)
    ).fetchall()
    if not rows:
        print("[ERR] 没有任务" if args.all else f"[ERR] 项目 {args.project} 没有任务")
        return 1

    projects = sorted({r["project_id"] for r in rows})
    print(f"项目：{', '.join(projects)}｜共 {len(rows)} 单")
    print(f"{'任务':<20}{'状态':<16}{'停滞':<7}{'等待':<16}{'权重':<9}{'次数':<5}{'执行器':<14}{'复审':<8}{'下一步'}")
    print("-" * 127)
    counts: dict[str, int] = {}
    for r in rows:
        task = get_task(con, r["task_id"])
        counts[task["execution_status"]] = counts.get(task["execution_status"], 0) + 1
        tries = con.execute("SELECT COUNT(*) c FROM attempts WHERE task_id=?",
                            (task["task_id"],)).fetchone()["c"]
        unmet = deps_unmet(con, task)
        review = (task.get("review_verdict") or ("待复" if task.get("review_required") else "-"))
        nxt = NEXT_ACTION.get(task["execution_status"], "?")
        wait = None if task["execution_status"] in TERMINAL else current_handoff(con, task["task_id"])
        wait_txt = f"等{wait['to_agent']} {_fmt_age(handoff_minutes(wait))}" if wait else "-"
        if task["execution_status"] == "COMPLETED":
            if task.get("review_required") and task.get("review_verdict") == "PASS":
                nxt = "verify（核验）"
            elif task.get("review_required") and task.get("review_verdict") == "REJECT":
                nxt = "retry（复审驳回，重做）"
        if unmet:
            nxt = f"等 {', '.join(unmet)}"
        if wait:
            nxt = f"等 {wait['to_agent']}（不催）"
        print(f"{STATUS_ICON.get(task['execution_status'], '·')} {task['task_id']:<18}"
              f"{task['execution_status']:<16}{_fmt_age(_age_minutes(task.get('updated_at'))):<7}"
              f"{wait_txt:<16}"
              f"{(task.get('weight') or 'standard'):<9}{tries:<5}"
              f"{(task.get('executor') or '-'):<14}{review:<8}{nxt}")
    con.close()
    print("-" * 127)
    print("状态分布：" + "｜".join(f"{k} {v}" for k, v in sorted(counts.items())))
    slots = load_bots()["slots"]
    if slots:
        print("岗位槽位：" + "｜".join(
            f"{s.get('slot')}{'✅' if s.get('enabled') else '⏸'}{s.get('model') or '-'}" for s in slots))
    stuck = sum(1 for r in rows if r["execution_status"] in ("FAILED", "BLOCKED"))
    if stuck:
        print(f"[WARN] {stuck} 单卡住，先处理 FAILED/BLOCKED 再往下召集")
    stalled = stalled_tasks(connect(args.db), rows, 120)
    if stalled:
        print(f"[WARN] {len(stalled)} 单停滞 ≥2 小时无人动："
              + "、".join(f"{t['task_id']}({_fmt_age(a)})" for t, a in stalled[:5])
              + "（跑 taskctl idle 看下一步）")
    return 0


def cmd_stats(args) -> int:
    """按执行器统计：单量、通过率、平均耗时、复审驳回率；用于每周复核调分工。"""
    con = connect(args.db)
    rows = con.execute("SELECT * FROM tasks").fetchall()
    attempts = con.execute("SELECT * FROM attempts").fetchall()
    by_exec: dict[str, dict] = {}
    for r in rows:
        ex = r["executor"] or "unknown"
        d = by_exec.setdefault(ex, {"tasks": 0, "verified": 0, "approved": 0,
                                    "failed": 0, "cancelled": 0,
                                    "review_pass": 0, "review_reject": 0, "secs": []})
        d["tasks"] += 1
        st = r["execution_status"]
        if st in ("VERIFIED", "OWNER_APPROVED"):
            d["verified"] += 1
        if st == "OWNER_APPROVED":
            d["approved"] += 1
        if st == "FAILED":
            d["failed"] += 1
        if st == "CANCELLED":
            d["cancelled"] += 1
        rv = (r["review_verdict"] if "review_verdict" in r.keys() else None) or ""
        if rv == "PASS":
            d["review_pass"] += 1
        elif rv == "REJECT":
            d["review_reject"] += 1

    for a in attempts:
        ex = a["executor"] or "unknown"
        d = by_exec.setdefault(ex, {"tasks": 0, "verified": 0, "approved": 0,
                                    "failed": 0, "cancelled": 0,
                                    "review_pass": 0, "review_reject": 0, "secs": []})
        if a["started_at"] and a["finished_at"] and (a["exit_code"] or 0) == 0:
            s = _dur_seconds(a["started_at"], a["finished_at"])
            if s is not None and s >= 0:
                d["secs"].append(s)

    lines = [f"# 分工复核（{now()}）", "",
             "| 执行器 | 单量 | VERIFIED+ | 已验收 | 失败 | 取消 | 复审通过 | 复审驳回 | 平均成功耗时 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for ex, d in sorted(by_exec.items()):
        avg = f"{sum(d['secs']) / len(d['secs']):.1f}s" if d["secs"] else "-"
        lines.append(f"| `{ex}` | {d['tasks']} | {d['verified']} | {d['approved']} | "
                     f"{d['failed']} | {d['cancelled']} | {d['review_pass']} | "
                     f"{d['review_reject']} | {avg} |")
    lines += ["", "## 判读规则（复核时照这个看）", "",
              "- 某通道**复审驳回率 > 30%** → 它不适合当主力，降为补充",
              "- 某通道**失败 > 2 单且都是超时/空回执** → 换通道或调预算",
              "- 新通道**连续 3 单全过、平均 < 10 秒** → 可升为主力",
              "- 审查与执行出现同模型 → 立刻纠正（写审分离）",
              "- 以上都只是建议；改分工要 Owner 一句确认，写进 OPERATIONS 并记 DEC"]

    out = "\n".join(lines) + "\n"
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out, encoding="utf-8")
        print(f"[OK] 复核报表: {p}")
    print(out)
    return 0


def cmd_export_ledger(args) -> int:
    con = connect(args.db)
    rows = con.execute("SELECT * FROM tasks ORDER BY created_at").fetchall()
    lines = ["# TASK_LEDGER（由 taskctl export-ledger 生成，勿手改）", "",
             "| task_id | project | attempt | agent | executor | status | approval |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| `{r['task_id']}` | {r['project_id']} | {r['attempt_id']} | "
                     f"{r['assigned_agent'] or '-'} | {r['executor'] or '-'} | "
                     f"`{r['execution_status']}` | {r['approval_status']} |")
    out = Path(args.out)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] 台账导出: {out}")
    return 0


def cmd_work(args) -> int:
    """工作树：一块请求可以挂子 work，子结果回来才向父返回。"""
    con = connect(args.db)
    init_db(con)
    if args.action == "list":
        print_work_tree(con, args.task)
        return 0
    if args.action == "open":
        if not args.task or not args.to or not args.title:
            raise SystemExit("[ERR] work open 需要 --task --to --title")
        w = open_work(con, args.task, args.to, args.title, args.parent, args.attempt)
        print(f"[OK] work {w['id']} 开：{w['owner_agent']}｜{w['title']}"
              + (f"｜父 {w['parent_id']}" if w['parent_id'] else ""))
        return 0
    if args.action == "close":
        if not args.work:
            raise SystemExit("[ERR] work close 需要 --work")
        close_work(con, args.work, args.result, args.note)
        return 0
    raise SystemExit(f"[ERR] 未知 action: {args.action}")


def cmd_context(args) -> int:
    """算上下文包大小；到 80% 落 checkpoint，区分「停顿点」与「半途」。"""
    con = connect(args.db)
    init_db(con)
    task = get_task(con, args.task)
    at = None
    try:
        at = get_attempt(con, task["task_id"], task["attempt_id"])
    except SystemExit:
        pass
    text = context_pack(con, task, at, args.budget)
    ratio = len(text) / max(1, args.budget)
    hand = current_handoff(con, task["task_id"])
    open_works = con.execute("SELECT COUNT(*) c FROM works WHERE task_id=? AND status=?",
                             (task["task_id"], WORK_OPEN)).fetchone()["c"]
    mode = "breakpoint" if context_stopping_point(task, hand, open_works) else "midway"
    print(f"上下文：{len(text)}/{args.budget} 字符（{ratio:.0%}）｜判定：{mode}")
    if ratio < CONTEXT_RATIO and not args.force:
        print("[OK] 未到 80%，不落 checkpoint")
        return 0
    folder = write_context_checkpoint(con, task, text, args.budget, ratio, mode)
    print(f"[OK] checkpoint 已落：{folder / 'checkpoint.md'}")
    if mode == "breakpoint":
        print("     到停顿点：开新 part，交接 note 带上 checkpoint")
    else:
        print("     仍在半途：就地 checkpoint，下一轮先 resume 再继续")
    return 0


def cmd_resume(args) -> int:
    """读最近一份续读包；没有 checkpoint 就明确说没有。"""
    root = CONTEXT_ROOT / args.task
    points = sorted(root.glob("*/checkpoint.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not points:
        raise SystemExit(f"[ERR] {args.task} 还没有 checkpoint；先跑 taskctl context --task {args.task}")
    latest = points[0]
    if args.json:
        print(latest.read_text(encoding="utf-8"))
    else:
        md = latest.with_name("checkpoint.md")
        print(md.read_text(encoding="utf-8") if md.is_file() else latest.read_text(encoding="utf-8"))
    return 0


def cmd_memory(args) -> int:
    """三层记忆：team / project / bot；改动写入 journal（含改前改后哈希）。"""
    if args.action == "add":
        if not args.text:
            raise SystemExit("[ERR] memory add 需要 --text")
        rec = memory_add(args.layer, args.text, args.by, args.reason,
                         args.project, args.agent, args.topic)
        print(f"[OK] 记忆已写入 {rec['path']}（{args.layer}）")
        return 0
    if args.action == "show":
        text = memory_show(args.layer, args.project, args.agent, args.topic)
        print(text if text else "（空）")
        return 0
    if args.action == "journal":
        journal = MEMORY_ROOT / "journal.jsonl"
        if not journal.is_file():
            print("（还没有 journal）")
            return 0
        rows = journal.read_text(encoding="utf-8").splitlines()[-args.limit:]
        for row in rows:
            try:
                rec = json.loads(row)
            except json.JSONDecodeError:
                continue
            print(f"{rec.get('ts')}｜{rec.get('layer')}｜{rec.get('project') or '-'}｜"
                  f"{rec.get('agent') or '-'}｜{rec.get('by')}｜{rec.get('reason') or ''}")
        return 0
    if args.action == "list":
        for layer in MEMORY_LAYERS:
            root = MEMORY_ROOT / layer
            files = sorted(root.glob("**/*.md")) if root.is_dir() else []
            print(f"{layer}：{len(files)} 份")
            for f in files:
                print(f"  {f.relative_to(MEMORY_ROOT)}")
        return 0
    raise SystemExit(f"[ERR] 未知 action: {args.action}")


def cmd_goal(args) -> int:
    """阶段目标：pending → working → reported → done；reported 不等于 done。"""
    con = connect(args.db)
    init_db(con)
    if args.action == "sync":
        if not args.plan:
            raise SystemExit("[ERR] goal sync 需要 --plan")
        specs = sync_goals_from_plan(Path(args.plan), args.project)
        created = 0
        for spec in specs:
            if con.execute("SELECT 1 FROM goals WHERE goal_id=?", (spec["goal_id"],)).fetchone():
                continue
            con.execute("INSERT INTO goals(goal_id,project,name,acceptance,task_ids,status,created_at,updated_at) "
                        "VALUES(?,?,?,?,?,?,?,?)",
                        (spec["goal_id"], spec["project"], spec["name"], spec["acceptance"],
                         j(spec["task_ids"]), "pending", now(), now()))
            created += 1
        con.commit()
        print(f"[OK] 从 plan 同步 {len(specs)} 个阶段目标，新建 {created} 个")
        return 0
    if args.action == "create":
        if not (args.project and args.name and args.acceptance):
            raise SystemExit("[ERR] goal create 需要 --project --name --acceptance")
        task_ids = args.tasks or []
        for tid in task_ids:
            if con.execute("SELECT 1 FROM tasks WHERE task_id=?", (tid,)).fetchone() is None:
                raise SystemExit(f"[ERR] 阶段引用了不存在的单: {tid}")
        seq = con.execute("SELECT COUNT(*) c FROM goals WHERE project=?", (args.project,)).fetchone()["c"] + 1
        gid = args.goal_id or f"G-{args.project}-{seq:02d}"
        if con.execute("SELECT 1 FROM goals WHERE goal_id=?", (gid,)).fetchone():
            raise SystemExit(f"[ERR] goal 已存在: {gid}")
        con.execute("INSERT INTO goals(goal_id,project,name,acceptance,task_ids,status,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (gid, args.project, args.name, args.acceptance, j(task_ids), "pending", now(), now()))
        con.commit()
        print(f"[OK] 阶段目标 {gid} 建：{args.name}（pending）")
        return 0
    if args.action == "list":
        rows = con.execute("SELECT * FROM goals" + (" WHERE project=?" if args.project else "") +
                           " ORDER BY goal_id", (args.project,) if args.project else ()).fetchall()
        if not rows:
            print("（没有阶段目标）")
            return 0
        print(f"{'goal':<18}{'状态':<10}{'阶段':<24}{'任务'}")
        for r in rows:
            print(f"{r['goal_id']:<18}{r['status']:<10}{r['name']:<24}{r['task_ids']}")
        return 0
    g = get_goal(con, args.goal)
    if args.action == "start":
        set_goal_status(con, g["goal_id"], "working", args.note or "开跑")
        print(f"[OK] {g['goal_id']} → working")
        return 0
    if args.action == "report":
        evidence = args.evidence
        if not evidence:
            raise SystemExit("[ERR] report 必须带 --evidence（文件路径或一句可核验的事实）")
        set_goal_status(con, g["goal_id"], "reported", args.note or "已交", evidence)
        print(f"[OK] {g['goal_id']} → reported（只是交了，还不是 done）")
        return 0
    if args.action == "rework":
        if not args.note:
            raise SystemExit("[ERR] rework 必须写 --note（哪里没过、改什么）")
        set_goal_status(con, g["goal_id"], "rework", args.note, args.evidence)
        print(f"[OK] {g['goal_id']} → rework")
        return 0
    if args.action == "done":
        if args.by != OWNER_ID:
            raise SystemExit(f"[ERR] done 只能由 {OWNER_ID} 签收")
        if not args.evidence:
            raise SystemExit("[ERR] done 必须带 --evidence")
        ok, bad = goal_tasks_verified(con, g["task_ids"])
        if not ok:
            raise SystemExit("[ERR] 证据闸没过，以下任务未 VERIFIED/OWNER_APPROVED：" + "、".join(bad))
        set_goal_status(con, g["goal_id"], "done", args.note or "Owner 签收", args.evidence)
        print(f"[OK] {g['goal_id']} → done")
        return 0
    raise SystemExit(f"[ERR] 未知 action: {args.action}")


# ---------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="taskctl", description="Guli Task Protocol v0.1")
    p.add_argument("--db", default=None, help="数据库路径（默认 factory.db）")
    p.add_argument("--approval-profile", choices=["legacy", "integrated"], default="legacy",
                   help="integrated: code/test 必须关联当前版本双批准，并唯一认领")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(func=cmd_init)
    lk = sub.add_parser("link-release", help="把 code/test 工单关联到试点版本权威库（同一 SQLite）")
    lk.add_argument("--task", required=True)
    lk.add_argument("--scope", required=True)
    lk.add_argument("--version", type=int, required=True)
    lk.add_argument("--digest", required=True)
    lk.set_defaults(func=cmd_link_release)

    c = sub.add_parser("create")
    c.add_argument("--task-id", required=True)
    c.add_argument("--project", required=True)
    c.add_argument("--type", required=True,
                   choices=["research", "prd", "design", "code", "test", "content", "deploy", "review"])
    c.add_argument("--title", required=True)
    c.add_argument("--agent", required=True)
    c.add_argument("--executor", required=True,
                   choices=["codex", "minimax", "deepseek", "deepseek-api", "minimax-api", "workbuddy", "doubao", "dsh-agent", "mock"])
    c.add_argument("--inputs", nargs="+", required=True)
    c.add_argument("--criteria", nargs="+", required=True)
    c.add_argument("--check", action="append", default=None,
                   help="机器可判定验收规则（JSON），可多次：{\"type\":\"json_equals\",\"file\":\"x.json\",\"field\":\"a.b\",\"value\":1}")
    c.add_argument("--allow", nargs="*", default=None)
    c.add_argument("--forbid", nargs="*", default=None)
    c.add_argument("--forbid-note", default="")
    c.add_argument("--cmd", nargs="*", default=None)
    c.add_argument("--network", action="store_true")
    c.add_argument("--review", action="store_true", help="要求独立复审（另一个模型签 PASS 才能 verify）")
    c.add_argument("--depends-on", nargs="+", default=[], help="依赖的工单（它们 verify 通过后才允许开跑）")
    c.add_argument("--weight", choices=["light", "standard", "heavy"], default="standard",
                   help="工单重量：light=轻活，complete 后直接 VERIFIED，不进复审/审批")
    c.add_argument("--no-contract", action="store_true", help="跳过项目合同校验（仅临时验证用）")
    c.add_argument("--unit", default=None, help="挂到哪个功能单元（编号，须先 unit --add）")
    c.set_defaults(func=cmd_create)

    dr = sub.add_parser("draft", help="拆单草稿：验收标准没写齐只能存草稿，草稿派不出去、跑不起来")
    dr.add_argument("--project", required=True)
    dr.add_argument("--task-id", default=None)
    dr.add_argument("--add", action="store_true", help="存/改草稿")
    dr.add_argument("--rm", action="store_true", help="删草稿")
    dr.add_argument("--promote", action="store_true", help="草稿转正为工单（标准必须已写齐）")
    dr.add_argument("--title", default=None)
    dr.add_argument("--type", default="content",
                    choices=["research", "prd", "design", "code", "test", "content", "deploy", "review"])
    dr.add_argument("--executor", default="dsh-agent",
                    choices=["codex", "minimax", "deepseek", "deepseek-api", "minimax-api",
                             "workbuddy", "doubao", "dsh-agent", "mock"])
    dr.add_argument("--agent", default="", help="岗位槽位（默认 执行01）")
    dr.add_argument("--unit", default=None, help="挂到哪个功能单元")
    dr.add_argument("--criteria", nargs="*", default=None, help="验收标准，一条一个参数；可以不给")
    dr.add_argument("--inputs", nargs="*", default=None, help="输入文件/目录；不给就用项目 PRD")
    dr.add_argument("--allow", nargs="*", default=None)
    dr.add_argument("--forbid", nargs="*", default=None)
    dr.add_argument("--review", action="store_true", help="转正时要求独立复审")
    dr.add_argument("--check", action="append", default=None,
                    help="机器可判定的验收规则（JSON），可多次；转正时原样带进工单")
    dr.add_argument("--note", default="")
    dr.set_defaults(func=cmd_draft)

    sq = sub.add_parser("squad", help="一句话召集：按 plan.json 建单→派人→分轮并行→汇总")
    sq.add_argument("--project", default=None, help="项目（也可写在 plan.json 的 project 字段）")
    sq.add_argument("--plan", required=True, help="召集计划 plan.json")
    sq.add_argument("--verify", action="store_true", help="每单跑完顺手 verify（需复审的单仍会被拦住）")
    sq.set_defaults(func=cmd_squad)

    ct = sub.add_parser("contract", help="生成/查看项目合同模板（docs/projects/<project>/CONTRACT.md）")
    ct.add_argument("--project", required=True)
    ct.add_argument("--force", action="store_true", help="覆盖已有合同（谨慎）")
    ct.set_defaults(func=cmd_contract)

    pr = sub.add_parser("prd", help="PRD 收件口：校验外部 PRD 结构并起草项目合同")
    pr.add_argument("--project", default=None, help="项目编号（如 GULI-TAX）")
    pr.add_argument("--file", default=None, help="外部 PRD 文件（md/txt）")
    pr.add_argument("--text", default=None, help="直接给 PRD 正文")
    pr.add_argument("--template", action="store_true", help="生成 PRD 模板")
    pr.add_argument("--out", default=None, help="模板输出路径（配合 --template）")
    pr.set_defaults(func=cmd_prd)

    pf = sub.add_parser("prd-freeze", help="冻结一版 PRD（算整包 bundle 哈希）；文档一改就是新版本")
    pf.add_argument("--project", required=True)
    pf.add_argument("--doc", nargs="*", default=None,
                    help="指定文档（默认 PRD.md / CONTRACT.md / BRIEF.md）")
    pf.add_argument("--change", default="", help="变更理由；已确认过的版本再改必须写")
    pf.add_argument("--note", default="")
    pf.add_argument("--by", default=None)
    pf.set_defaults(func=cmd_prd_freeze)

    pc = sub.add_parser("prd-confirm", help="Owner 确认 PRD 版本：核对磁盘哈希后记人、记时间")
    pc.add_argument("--project", required=True)
    pc.add_argument("--version", type=int, default=0, help="确认哪一版（默认最新）")
    pc.add_argument("--by", default=None, help="确认人（默认 Owner）")
    pc.add_argument("--note", default="")
    pc.set_defaults(func=cmd_prd_confirm)

    pst = sub.add_parser("prd-status", help="看 PRD 各版本、确认人、文档是否漂移")
    pst.add_argument("--project", default=None)
    pst.add_argument("--all", action="store_true")
    pst.set_defaults(func=cmd_prd_status)

    pv = sub.add_parser("prd-verify", help="复核已确认版本对应的文档是否还是当初那份")
    pv.add_argument("--project", required=True)
    pv.set_defaults(func=cmd_prd_verify)

    un = sub.add_parser("unit", help="功能单元：给画布节点编号，工单挂在单元下")
    un.add_argument("--project", default=None)
    un.add_argument("--add", default="", help="单元编号，如 02A")
    un.add_argument("--name", default="", help="单元名称")
    un.add_argument("--parent", default="", help="父单元编号，如 02")
    un.add_argument("--kind", default="module", choices=["stage", "module", "page", "misc"])
    un.add_argument("--order", type=int, default=0)
    un.add_argument("--note", default="")
    un.add_argument("--rm", default="", help="删单元（下面有单时拒绝）")
    un.add_argument("--bind", default="", help="把已有工单挂到某单元（补历史用）")
    un.add_argument("--task", nargs="*", default=None, help="配合 --bind 给工单号")
    un.add_argument("--draft", action="store_true", help="按文档标题起草编号（默认只打印）")
    un.add_argument("--write", action="store_true", help="配合 --draft，把草稿写进库")
    un.add_argument("--doc", nargs="*", default=None)
    un.add_argument("--force", action="store_true")
    un.set_defaults(func=cmd_unit)

    tm = sub.add_parser("team", help="队伍卡：按模板生成或校验（一项目一队，执行与审查不同模型）")
    tm.add_argument("--project", default=None)
    tm.add_argument("--init", action="store_true", help="按模板生成 docs/teams/<项目>.md")
    tm.add_argument("--template", action="store_true", help="输出队伍卡模板")
    tm.add_argument("--out", default=None)
    tm.add_argument("--force", action="store_true")
    tm.set_defaults(func=cmd_team)

    a = sub.add_parser("assign")
    a.add_argument("--task", required=True)
    a.add_argument("--agent", required=True)
    a.add_argument("--executor", required=True,
                   choices=["codex", "minimax", "deepseek", "deepseek-api", "minimax-api", "workbuddy", "doubao", "dsh-agent", "mock"])
    a.add_argument("--note", default="", help="谁派的（审计用，例如「工作台派单」）")
    a.set_defaults(func=cmd_assign)

    ac = sub.add_parser("accept")
    ac.add_argument("--task", required=True)
    ac.set_defaults(func=cmd_accept)

    r = sub.add_parser("run")
    r.add_argument("--task", required=True)
    r.add_argument("--note", default="", help="谁开的跑（审计用，例如「工作台开跑」）")
    r.set_defaults(func=cmd_run)

    cp = sub.add_parser("complete")
    cp.add_argument("--task", required=True)
    cp.add_argument("--relay", action="store_true", help="用 dispatch 抓回的回执作为交付物（source=mcp-relay）")
    cp.set_defaults(func=cmd_complete)

    dp = sub.add_parser("dispatch", help="经 MCP 把任务派给 Bot 群并抓回执（默认群 GULI-PILOT-001 隔离试点）")
    dp.add_argument("--task", required=True)
    dp.add_argument("--group", default="GULI-PILOT-001 隔离试点")
    dp.add_argument("--bot", default=None, help="点对点直发到某个 Bot（优先于 --group）")
    dp.add_argument("--wait", type=int, default=40, help="单轮等待秒数")
    dp.add_argument("--polls", type=int, default=2, help="最多等待轮次")
    dp.add_argument("--fields", default=None,
                    help="要求执行器回执包含的 JSON 字段示例")
    dp.add_argument("--requirements", default=None, help="覆盖默认执行要求文本")
    dp.set_defaults(func=cmd_dispatch)

    rv = sub.add_parser("review", help="独立复审：把交付物交给另一个模型的 Bot 判 PASS/REJECT")
    rv.add_argument("--task", required=True)
    rv.add_argument("--group", default="GULI-PILOT-001 隔离试点")
    rv.add_argument("--bot", default=None, help="点对点直发复审（优先于 --group）")
    rv.add_argument("--reviewer", default="试点审查", help="复审 Bot 名（必须与执行者不同）")
    rv.add_argument("--model", default=None, help="复审模型标识（写进 review.json，用于查写审同模型）")
    rv.add_argument("--wait", type=int, default=40)
    rv.add_argument("--polls", type=int, default=2)
    rv.add_argument("--local", action="store_true",
                    help="不走 MCP：本机直连另一家族 API 复审（无令牌时用，通道如实标注 local-api）")
    rv.add_argument("--local-model", default="deepseek-flash", help="本机复审模型（默认 deepseek-flash）")
    rv.set_defaults(func=cmd_review)

    bd = sub.add_parser("board", help="一屏看项目：每单卡在哪个闸门、下一步做什么")
    bd.add_argument("--project", default="DEMO")
    bd.add_argument("--all", action="store_true", help="看全部项目")
    bd.set_defaults(func=cmd_board)

    il = sub.add_parser("idle", help="卡点巡检：列出停滞超过 N 分钟的单（非终态）")
    il.add_argument("--project", default="LOCAL")
    il.add_argument("--all", action="store_true")
    il.add_argument("--minutes", type=float, default=120)
    il.add_argument("--note-ledger", action="store_true", help="给每个停滞的单落一条 idle_alert 账")
    il.set_defaults(func=cmd_idle)

    ho = sub.add_parser("handoff", help="记一次等待：我把东西交给谁了（只记账，不自动催）")
    ho.add_argument("--task", required=True)
    ho.add_argument("--to", required=True, help="在等谁（岗位名或 Bot 名）")
    ho.add_argument("--from-agent", default="主脑", help="转交人（默认主脑）")
    ho.add_argument("--reason", default="", help="为什么交、等什么")
    ho.add_argument("--attempt", default=None)
    ho.add_argument("--prompt", action="store_true", help="同时打印带硬线的转交提示词")
    ho.set_defaults(func=cmd_handoff)

    hb = sub.add_parser("handback", help="结算等待：谁回来了、结果是什么、等了多久")
    hb.add_argument("--task", required=True)
    hb.add_argument("--result", choices=["pass", "reject", "note"], default="note")
    hb.add_argument("--note", default="")
    hb.add_argument("--actor", default="主脑")
    hb.set_defaults(func=cmd_handback)

    wk = sub.add_parser("work", help="工作树：父/子 work，子结果回父；等结果的岗位不许再接活")
    wk.add_argument("action", choices=["open", "close", "list"])
    wk.add_argument("--work", default=None, help="work id（close 用）")
    wk.add_argument("--task", default=None)
    wk.add_argument("--to", default=None, help="接这块 work 的岗位/Bot")
    wk.add_argument("--title", default=None, help="要做什么，结果长什么样")
    wk.add_argument("--parent", default=None, help="父 work id")
    wk.add_argument("--attempt", default=None)
    wk.add_argument("--result", choices=["pass", "reject", "note"], default="note")
    wk.add_argument("--note", default="")
    wk.set_defaults(func=cmd_work)

    cx = sub.add_parser("context", help="上下文管家：算预算，到 80%% 落 checkpoint")
    cx.add_argument("--task", required=True)
    cx.add_argument("--budget", type=int, default=CONTEXT_BUDGET_DEFAULT,
                    help=f"上下文预算（字符，默认 {CONTEXT_BUDGET_DEFAULT}）")
    cx.add_argument("--force", action="store_true", help="没到 80%% 也落 checkpoint")
    cx.set_defaults(func=cmd_context)

    rs = sub.add_parser("resume", help="读最近一份 checkpoint，接着干")
    rs.add_argument("--task", required=True)
    rs.add_argument("--json", action="store_true")
    rs.set_defaults(func=cmd_resume)

    me = sub.add_parser("memory", help="三层记忆：team/project/bot，改动写 journal")
    me.add_argument("action", choices=["add", "show", "journal", "list"])
    me.add_argument("--layer", choices=MEMORY_LAYERS, default="team")
    me.add_argument("--project", default=None)
    me.add_argument("--agent", default=None)
    me.add_argument("--topic", default=None)
    me.add_argument("--text", default=None)
    me.add_argument("--by", default="主脑")
    me.add_argument("--reason", default="")
    me.add_argument("--limit", type=int, default=10)
    me.set_defaults(func=cmd_memory)

    gl = sub.add_parser("goal", help="阶段目标：pending→working→reported→done，reported 不等于 done")
    gl.add_argument("action", choices=["create", "list", "start", "report", "done", "rework", "sync"])
    gl.add_argument("--goal", default=None)
    gl.add_argument("--project", default=None)
    gl.add_argument("--name", default=None)
    gl.add_argument("--acceptance", default=None)
    gl.add_argument("--tasks", nargs="*", default=None)
    gl.add_argument("--evidence", default=None, help="文件路径或一句可核验的事实")
    gl.add_argument("--note", default="")
    gl.add_argument("--by", default="主脑")
    gl.add_argument("--plan", default=None, help="goal sync 用 plan.json")
    gl.add_argument("--goal-id", default=None)
    gl.set_defaults(func=cmd_goal)

    fl = sub.add_parser("fail", help="标失败并分类型：content=干错了，provider=通道坏了")
    fl.add_argument("--task", required=True)
    fl.add_argument("--kind", choices=["content", "provider"], required=True)
    fl.add_argument("--note", default="")
    fl.add_argument("--attempt", default=None)
    fl.set_defaults(func=cmd_fail)

    sl2 = sub.add_parser("seal", help="定版：从审稿件按字节拷成成品；免二次复审要留 diff 凭证")
    sl2.add_argument("--task", required=True)
    sl2.add_argument("--src", required=True, help="审稿件（唯一真相）")
    sl2.add_argument("--dst", required=True, help="成品文件")
    sl2.add_argument("--prev", default=None, help="上一稿（免二次复审时必填，用于 diff）")
    sl2.add_argument("--waive-rereview", action="store_true", help="免二次复审（只允许纯删除，且须写理由）")
    sl2.add_argument("--waive-reason", default="", help="复核员指定的改动是什么")
    sl2.add_argument("--attempt", default=None)
    sl2.add_argument("--register", action="store_true", help="同时登记进 attempt 的交付物指纹")
    sl2.set_defaults(func=cmd_seal)

    at2 = sub.add_parser("attach", help="补档：把外部成品并入新 attempt（retry 后用），再走复审")
    at2.add_argument("--task", required=True)
    at2.add_argument("--attempt", default=None)
    at2.add_argument("--files", nargs="+", required=True)
    at2.add_argument("--note", default="")
    at2.add_argument("--append", action="store_true",
                     help="只把成品追加进交付指纹表，不改状态（单已 COMPLETED 时用）")
    at2.set_defaults(func=cmd_attach)

    bl = sub.add_parser("baseline", help="执行前拍仓库基线（run 之前跑），用于事后证明只动了该动的文件")
    bl.add_argument("--task", required=True)
    bl.add_argument("--attempt", default=None)
    bl.add_argument("--dirs", nargs="+", default=None)
    bl.add_argument("--force", action="store_true")
    bl.set_defaults(func=cmd_baseline)

    bd = sub.add_parser("baseline-diff", help="执行后对比基线，出新增/删除/改动清单")
    bd.add_argument("--task", required=True)
    bd.add_argument("--attempt", default=None)
    bd.add_argument("--note", default="")
    bd.set_defaults(func=cmd_baseline_diff)

    dv = sub.add_parser("deliverables", help="重定交付清单：把过程件摘出复审指纹表")
    dv.add_argument("--task", required=True)
    dv.add_argument("--attempt", default=None)
    dv.add_argument("--files", nargs="+", required=True)
    dv.add_argument("--reason", required=True)
    dv.set_defaults(func=cmd_deliverables)

    ck = sub.add_parser("checks", help="增补机器可判定的验收项（不动已有标准，逐条入账）")
    ck.add_argument("--task", required=True)
    ck.add_argument("--add", action="append", required=True,
                    help='JSON：{"type":"char_count","file":"out/x.md","select":{...},"min":100,"max":150}')
    ck.add_argument("--reason", required=True, help="为什么要增补，写清依据")
    ck.set_defaults(func=cmd_checks)

    dc = sub.add_parser("doctor", help="自检：库、执行器、槽位、账本、MCP（输出已擦敏）")
    dc.set_defaults(func=cmd_doctor)

    v = sub.add_parser("verify")
    v.add_argument("--task", required=True)
    v.set_defaults(func=cmd_verify)

    ap = sub.add_parser("approve")
    ap.add_argument("--task", required=True)
    ap.add_argument("--by", required=True)
    ap.add_argument("--reject", action="store_true")
    ap.add_argument("--request", default=None, help="待审批单 id（有 pending 时必须对上）")
    ap.add_argument("--note", default="")
    ap.set_defaults(func=cmd_approve)

    sc = sub.add_parser("signcheck", help="签收复核：交付物指纹、整包哈希、盘上漂移（只读）")
    sc.add_argument("--batch", default="all", choices=["A", "B", "C", "D", "all"])
    sc.add_argument("--task", default=None)
    sc.add_argument("--only", default="all", choices=["all", "can", "signed"])
    sc.add_argument("--json", action="store_true")
    sc.set_defaults(func=cmd_signcheck)

    ar = sub.add_parser("request-approval", help="开一张 Owner 审批单（有 id、有有效期）")
    ar.add_argument("--task", required=True)
    ar.add_argument("--ttl-hours", type=float, default=48)
    ar.add_argument("--note", default="")
    ar.set_defaults(func=cmd_request_approval)

    al = sub.add_parser("approvals", help="列审批单：待答/已答/已过期")
    al.add_argument("--task", default=None)
    al.set_defaults(func=cmd_approvals)

    se = sub.add_parser("search", help="全文检索证据与文档（FTS5 trigram，中文不分词）")
    se.add_argument("--query", required=True)
    se.add_argument("--limit", type=int, default=8)
    se.add_argument("--rebuild", action="store_true", help="重建索引")
    se.add_argument("--no-refresh", action="store_true", help="不刷新，只查现有索引")
    se.add_argument("--verbose", action="store_true")
    se.set_defaults(func=cmd_search)

    rt = sub.add_parser("retry")
    rt.add_argument("--task", required=True)
    rt.set_defaults(func=cmd_retry)

    cn = sub.add_parser("cancel")
    cn.add_argument("--task", required=True)
    cn.add_argument("--note", default="")
    cn.set_defaults(func=cmd_cancel)

    ad = sub.add_parser("adopt", help="导入协议库建立之前完成的外部任务（仅登记事实）")
    ad.add_argument("--task-id", required=True)
    ad.add_argument("--project", required=True)
    ad.add_argument("--type", required=True,
                    choices=["research", "prd", "design", "code", "test", "content", "deploy", "review"])
    ad.add_argument("--title", required=True)
    ad.add_argument("--agent", required=True)
    ad.add_argument("--executor", required=True,
                    choices=["codex", "minimax", "deepseek", "deepseek-api", "minimax-api", "workbuddy", "doubao", "dsh-agent", "mock"])
    ad.add_argument("--attempt", required=True, help="原尝试编号，如 A03-2")
    ad.add_argument("--evidence", required=True, help="原始证据目录（绝对路径）")
    ad.add_argument("--status", default="OWNER_APPROVED",
                    choices=["VERIFIED", "OWNER_APPROVED", "COMPLETED", "FAILED", "CANCELLED"])
    ad.add_argument("--approved-by", default=OWNER_ID)
    ad.add_argument("--inputs", nargs="*", default=None)
    ad.add_argument("--outputs", nargs="*", default=None,
                    help="外部成品文件：拷进证据目录、按字节入账（补单用）")
    ad.add_argument("--review", action="store_true", help="补单仍要走独立复审（standard 闸门）")
    ad.add_argument("--criteria", default=None, help="验收标准 JSON 数组，如 '[\"地址一字不差\",\"无价格数字\"]'")
    ad.add_argument("--note", default="")
    ad.set_defaults(func=cmd_adopt)

    ls = sub.add_parser("list")
    ls.add_argument("--project", default=None)
    ls.set_defaults(func=cmd_list)

    sh = sub.add_parser("show")
    sh.add_argument("--task", required=True)
    sh.set_defaults(func=cmd_show)

    ex = sub.add_parser("export-ledger")
    ex.add_argument("--out", required=True)
    ex.set_defaults(func=cmd_export_ledger)

    st = sub.add_parser("stats", help="按执行器统计通过率/耗时/复审驳回，供每周复核")
    st.add_argument("--out", default=None)
    st.set_defaults(func=cmd_stats)

    sl = sub.add_parser("slot", help="岗位槽位：槽位是身份、模型是属性（docs/agents/bots.json）")
    sl.add_argument("action", choices=["list", "bind", "enable", "disable", "remove", "brief"])
    sl.add_argument("--slot", default=None, help="槽位号，如 执行01 / 复审01")
    sl.add_argument("--name", default=None, help="岗位全名，如 谷粒·执行01")
    sl.add_argument("--role", default=None, choices=["exec", "review", "main", "video", "copy"])
    sl.add_argument("--instructions", default=None,
                    help="岗位模板路径（相对仓库根），如 docs/agents/roles/口播手.md")
    sl.add_argument("--executor", default=None,
                    choices=["codex", "minimax", "deepseek", "deepseek-api", "minimax-api",
                             "workbuddy", "doubao", "dsh-agent", "mock"])
    sl.add_argument("--model", default=None, help="模型标识，如 MiniMax-M3.1-Flash")
    sl.add_argument("--bot-id", default=None, help="DSH 里的 Bot id（换模型不动它）")
    sl.add_argument("--enabled", action="store_true")
    sl.add_argument("--disabled", action="store_true")
    sl.set_defaults(func=cmd_slot)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # 子命令里 --task 与 create 的 --task-id 统一成 args.task_id
    if getattr(args, "task_id", None) is None:
        args.task_id = getattr(args, "task", None)
    con = connect(args.db)
    init_db(con)
    try:
        return args.func(args)
    finally:
        close_all()


if __name__ == "__main__":
    raise SystemExit(main())
