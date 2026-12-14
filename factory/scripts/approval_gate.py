"""Explicit isolated profile linking taskctl to the versioned pilot authority."""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot" / "approval_pilot"))
import pilot  # noqa: E402


def _required(task, profile, link):
    return profile == "integrated" and (task["task_type"] in ("code", "test") or link is not None)


def check(con, task, profile, hash_file, hash_tree, claim=None, hold=False):
    """Validate and optionally make a unique, durable pre-effect claim in one DB transaction."""
    link = con.execute("SELECT * FROM approval_links WHERE task_id=?", (task["task_id"],)).fetchone()
    if not _required(task, profile, link):
        return None
    if link is None:
        raise ValueError("integrated code/test task has no release link")
    con.execute("BEGIN IMMEDIATE")
    try:
        r = pilot.require_current(con, link["scope"], link["version"], link["digest"])
        pilot.approvals(con, r)
        if json.loads(link["input_hashes"]) != task["input_hashes"]:
            raise ValueError("linked task input hashes differ")
        for raw, expected in task["input_hashes"].items():
            path = Path(raw)
            if not path.exists():
                raise ValueError("task input missing")
            actual = hash_file(path) if path.is_file() else hash_tree(path)
            if actual != expected:
                raise ValueError("current task input hash differs")
        if claim:
            con.execute("INSERT INTO integrated_claims(task_id,version,attempt_id,channel,state,claimed_at) "
                        "VALUES(?,?,?,?,?,datetime('now'))",
                        (task["task_id"], link["version"], task["attempt_id"], claim, "uncertain"))
        if not hold:
            con.commit()
    except Exception:
        con.rollback()
        raise
    return dict(link)


def link_task(con, task, scope, version, digest, hash_file, hash_tree):
    if task["task_type"] not in ("code", "test"):
        raise ValueError("only code/test tasks can be linked in this candidate")
    r = pilot.require_current(con, scope, version, digest)
    if r["digest"] != digest:
        raise ValueError("release digest mismatch")
    for raw, expected in task["input_hashes"].items():
        p = Path(raw)
        if not p.exists() or (hash_file(p) if p.is_file() else hash_tree(p)) != expected:
            raise ValueError("input hash differs at link time")
    con.execute("INSERT INTO approval_links VALUES(?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET "
                "scope=excluded.scope,version=excluded.version,digest=excluded.digest,"
                "input_hashes=excluded.input_hashes",
                (task["task_id"], scope, version, digest, json.dumps(task["input_hashes"], sort_keys=True)))
    con.commit()


def receipt(text, task, link):
    body = json.loads(text)
    expected = {"task_id": task["task_id"], "attempt_id": task["attempt_id"],
                "scope": link["scope"], "version": link["version"], "release_digest": link["digest"]}
    if not isinstance(body, dict) or any(body.get(k) != v for k, v in expected.items()):
        raise ValueError("receipt task/attempt/release correlation mismatch")
    if body.get("status") != "PASS" or not isinstance(body.get("checks"), dict):
        raise ValueError("receipt status/checks invalid")
    return body
