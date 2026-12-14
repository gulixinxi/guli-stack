"""Offline, simulated approval-flow pilot. No dispatch or process execution."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

SCOPES = ("FOLLOWUP", "CONTACTS")
MINOR_KINDS = ("administrative_note", "cosmetic_note")


class PilotError(Exception):
    pass


def clock():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(scope, *parts):
    h = hashlib.sha256()
    for part in (scope.encode("ascii"), *parts):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return h.hexdigest()


def contained(path, root):
    p = Path(path).resolve()
    if not p.is_relative_to(root.resolve()):
        raise PilotError("path must remain inside this scratch directory")
    return p


class DemoIdentityProvider:
    """Inject a real provider only in a separate integration; this one is simulation."""

    def resolve(self, actor, role):
        if not actor or not actor.strip() or any(c.isspace() for c in actor):
            raise PilotError("actor must be one nonempty token")
        return {"actor": actor, "role": role, "provider": "SIMULATED_LOCAL_ROLE"}


def connect(path):
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS releases(
      scope TEXT NOT NULL, version INTEGER NOT NULL, requirements BLOB NOT NULL,
      prototype BLOB NOT NULL, acceptance BLOB NOT NULL, digest TEXT NOT NULL,
      created_at TEXT NOT NULL, actor TEXT NOT NULL, reason TEXT NOT NULL,
      PRIMARY KEY(scope, version));
    CREATE TRIGGER IF NOT EXISTS immutable_release_update BEFORE UPDATE ON releases
      BEGIN SELECT RAISE(ABORT, 'immutable release'); END;
    CREATE TRIGGER IF NOT EXISTS immutable_release_delete BEFORE DELETE ON releases
      BEGIN SELECT RAISE(ABORT, 'immutable release'); END;
    CREATE TABLE IF NOT EXISTS current_release(scope TEXT PRIMARY KEY, version INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS decisions(
      scope TEXT NOT NULL, version INTEGER NOT NULL, role TEXT NOT NULL,
      decision TEXT NOT NULL, actor TEXT NOT NULL, at TEXT NOT NULL,
      digest TEXT NOT NULL, reason TEXT NOT NULL,
      PRIMARY KEY(scope, version, role));
    CREATE TRIGGER IF NOT EXISTS immutable_decision_update BEFORE UPDATE ON decisions
      BEGIN SELECT RAISE(ABORT, 'immutable decision'); END;
    CREATE TRIGGER IF NOT EXISTS immutable_decision_delete BEFORE DELETE ON decisions
      BEGIN SELECT RAISE(ABORT, 'immutable decision'); END;
    CREATE TABLE IF NOT EXISTS pilot_attempts(
      scope TEXT NOT NULL, attempt TEXT NOT NULL, version INTEGER NOT NULL,
      digest TEXT NOT NULL, executor TEXT NOT NULL, claimed_at TEXT NOT NULL,
      evidence BLOB, evidence_digest TEXT, evidence_at TEXT,
      verified_by TEXT, verified_at TEXT, verified_digest TEXT,
      handover_at TEXT, PRIMARY KEY(scope, attempt));
    CREATE TABLE IF NOT EXISTS notes(
      id INTEGER PRIMARY KEY, scope TEXT NOT NULL, version INTEGER NOT NULL,
      kind TEXT NOT NULL, text TEXT NOT NULL, actor TEXT NOT NULL,
      at TEXT NOT NULL, reason TEXT NOT NULL);
    """)
    return db


def release(db, scope, version=None):
    if scope not in SCOPES:
        raise PilotError("unsupported scope")
    if version is None:
        row = db.execute("SELECT version FROM current_release WHERE scope=?", (scope,)).fetchone()
        if not row:
            raise PilotError("scope has no release")
        version = row["version"]
    row = db.execute("SELECT * FROM releases WHERE scope=? AND version=?", (scope, version)).fetchone()
    if not row:
        raise PilotError("release not found")
    if digest(scope, row["requirements"], row["prototype"], row["acceptance"]) != row["digest"]:
        raise PilotError("persisted release digest mismatch")
    return row


def current_version(db, scope):
    return release(db, scope)["version"]


def require_current(db, scope, version, supplied_digest):
    row = release(db, scope)
    if row["version"] != version or row["digest"] != supplied_digest:
        raise PilotError("stale or incorrect release version/digest")
    return row


def approvals(db, row):
    decisions = db.execute("SELECT * FROM decisions WHERE scope=? AND version=?",
                           (row["scope"], row["version"])).fetchall()
    by_role = {d["role"]: d for d in decisions}
    if not all(r in by_role and by_role[r]["decision"] == "approved" and
               by_role[r]["digest"] == row["digest"] for r in ("customer", "owner")):
        raise PilotError("both exact-release approvals required")
    if by_role["customer"]["actor"] == by_role["owner"]["actor"]:
        raise PilotError("customer and owner identities must differ")


def identity(provider, actor, role):
    ident = provider.resolve(actor, role)
    if ident.get("actor") != actor or ident.get("role") != role:
        raise PilotError("identity provider role mismatch")
    return ident


def make_release(db, scope, actor, reason, req, proto, acceptance):
    if scope not in SCOPES:
        raise PilotError("unsupported scope")
    if not reason.strip() or any(not b for b in (req, proto, acceptance)):
        raise PilotError("reason and all three nonempty release components required")
    try:
        criteria = json.loads(acceptance)
    except (ValueError, UnicodeError) as exc:
        raise PilotError("acceptance must be UTF-8 JSON") from exc
    if not isinstance(criteria, dict) or not criteria or any(
        not isinstance(k, str) or not k or not isinstance(v, (str, int, float, bool))
        for k, v in criteria.items()
    ):
        raise PilotError("acceptance must be a nonempty object of scalar expected values")
    db.execute("BEGIN IMMEDIATE")
    try:
        old = db.execute("SELECT version FROM current_release WHERE scope=?", (scope,)).fetchone()
        version = old["version"] + 1 if old else 1
        d = digest(scope, req, proto, acceptance)
        db.execute("INSERT INTO releases VALUES(?,?,?,?,?,?,?,?,?)",
                   (scope, version, req, proto, acceptance, d, clock(), actor, reason))
        db.execute("INSERT INTO current_release(scope,version) VALUES(?,?) ON CONFLICT(scope) DO UPDATE SET version=excluded.version",
                   (scope, version))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"scope": scope, "version": version, "digest": d, "state": "PENDING_BOTH_APPROVALS"}


def decide(db, provider, scope, version, supplied_digest, actor, role, decision, reason):
    identity(provider, actor, role)
    if role not in ("customer", "owner") or not reason.strip():
        raise PilotError("customer/owner role and reason required")
    db.execute("BEGIN IMMEDIATE")
    try:
        row = require_current(db, scope, version, supplied_digest)
        existing = db.execute("SELECT * FROM decisions WHERE scope=? AND version=? AND role=?",
                              (scope, version, role)).fetchone()
        if existing:
            raise PilotError("role already decided this release; create a new release")
        if role == "owner" and decision == "approved":
            cust = db.execute("SELECT * FROM decisions WHERE scope=? AND version=? AND role='customer'",
                              (scope, version)).fetchone()
            if not cust or cust["decision"] != "approved" or cust["digest"] != row["digest"]:
                raise PilotError("customer must confirm exact digest first")
            if cust["actor"] == actor:
                raise PilotError("owner must differ from customer")
        db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?)",
                   (scope, version, role, decision, actor, clock(), row["digest"], reason))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"scope": scope, "version": version, "role": role, "decision": decision,
            "identity": "SIMULATED_LOCAL_ROLE"}


def claim(db, provider, scope, version, supplied_digest, attempt, actor):
    identity(provider, actor, "executor")
    if not attempt.strip():
        raise PilotError("attempt required")
    db.execute("BEGIN IMMEDIATE")
    try:
        row = require_current(db, scope, version, supplied_digest)
        approvals(db, row)
        db.execute("INSERT INTO pilot_attempts(scope,attempt,version,digest,executor,claimed_at) VALUES(?,?,?,?,?,?)",
                   (scope, attempt, version, row["digest"], actor, clock()))
        db.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        db.execute("ROLLBACK")
        raise PilotError("attempt already claimed") from exc
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"scope": scope, "attempt": attempt, "version": version, "claim": "SIMULATED_ONLY"}


def attempt_row(db, scope, attempt):
    row = db.execute("SELECT * FROM pilot_attempts WHERE scope=? AND attempt=?", (scope, attempt)).fetchone()
    if not row:
        raise PilotError("attempt not found")
    return row


def submit(db, provider, scope, attempt, actor, evidence):
    identity(provider, actor, "executor")
    try:
        body = json.loads(evidence)
    except (ValueError, UnicodeError) as exc:
        raise PilotError("evidence must be UTF-8 JSON") from exc
    if not isinstance(body, dict):
        raise PilotError("evidence must be a JSON object")
    db.execute("BEGIN IMMEDIATE")
    try:
        a = attempt_row(db, scope, attempt)
        require_current(db, scope, a["version"], a["digest"])
        if a["executor"] != actor or a["evidence"] is not None:
            raise PilotError("only claiming executor can submit once")
        ed = hashlib.sha256(evidence).hexdigest()
        db.execute("UPDATE pilot_attempts SET evidence=?,evidence_digest=?,evidence_at=? WHERE scope=? AND attempt=?",
                   (evidence, ed, clock(), scope, attempt))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"attempt": attempt, "evidence_digest": ed, "identity": "SIMULATED_LOCAL_ROLE"}


def verify(db, provider, scope, attempt, actor):
    identity(provider, actor, "verifier")
    db.execute("BEGIN IMMEDIATE")
    try:
        a = attempt_row(db, scope, attempt)
        r = require_current(db, scope, a["version"], a["digest"])
        approvals(db, r)
        if actor == a["executor"] or not a["evidence"] or a["verified_at"]:
            raise PilotError("independent verifier and unverified evidence required")
        if hashlib.sha256(a["evidence"]).hexdigest() != a["evidence_digest"]:
            raise PilotError("persisted evidence digest mismatch")
        body = json.loads(a["evidence"])
        expected = json.loads(r["acceptance"])
        if body.get("scope") != scope or body.get("version") != a["version"] or \
           body.get("release_digest") != r["digest"] or body.get("attempt") != attempt or \
           body.get("checks") != expected:
            raise PilotError("acceptance evidence does not match exact release and attempt")
        db.execute("UPDATE pilot_attempts SET verified_by=?,verified_at=?,verified_digest=? WHERE scope=? AND attempt=?",
                   (actor, clock(), a["evidence_digest"], scope, attempt))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"attempt": attempt, "verified_by": actor, "identity": "SIMULATED_LOCAL_ROLE"}


def handover(db, scope, attempt):
    db.execute("BEGIN IMMEDIATE")
    try:
        a = attempt_row(db, scope, attempt)
        r = require_current(db, scope, a["version"], a["digest"])
        approvals(db, r)
        if not a["verified_by"] or a["verified_by"] == a["executor"] or a["handover_at"] or \
           not a["evidence"] or hashlib.sha256(a["evidence"]).hexdigest() != a["verified_digest"]:
            raise PilotError("current independently verified evidence required")
        db.execute("UPDATE pilot_attempts SET handover_at=? WHERE scope=? AND attempt=?",
                   (clock(), scope, attempt))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"scope": scope, "attempt": attempt, "handover": "SIMULATED_ONLY"}


def minor_note(db, provider, scope, actor, kind, note, reason):
    identity(provider, actor, "note_author")
    if kind not in MINOR_KINDS or not note.strip() or not reason.strip():
        raise PilotError("only administrative_note or cosmetic_note with text and reason allowed")
    if kind == "cosmetic_note" and ("\n" in note or len(note) > 300):
        raise PilotError("cosmetic note must be a short standalone note")
    db.execute("BEGIN IMMEDIATE")
    try:
        v = current_version(db, scope)
        db.execute("INSERT INTO notes(scope,version,kind,text,actor,at,reason) VALUES(?,?,?,?,?,?,?)",
                   (scope, v, kind, note, actor, clock(), reason))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return {"scope": scope, "version": v, "kind": kind, "approvals_preserved": True}


def parser():
    p = argparse.ArgumentParser(description="Offline simulated approval pilot; no real dispatch.")
    p.add_argument("--db", required=True, help="SQLite path inside scratch directory")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("release", "major-change"):
        s = sub.add_parser(name, help="Create pending immutable scoped release")
        s.add_argument("--scope", choices=SCOPES, required=True)
        s.add_argument("--actor", required=True)
        s.add_argument("--reason", required=True)
        for field in ("requirements", "prototype", "acceptance"):
            s.add_argument("--" + field, required=True, help="Input file inside scratch directory")
    s = sub.add_parser("rollback", help="Copy an old release into a NEW pending version")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--from-version", type=int, required=True)
    s.add_argument("--actor", required=True)
    s.add_argument("--reason", required=True)
    for name in ("confirm", "approve", "reject"):
        s = sub.add_parser(name)
        s.add_argument("--scope", choices=SCOPES, required=True)
        s.add_argument("--version", type=int, required=True)
        s.add_argument("--digest", required=True)
        s.add_argument("--actor", required=True)
        s.add_argument("--reason", required=True)
        if name == "reject":
            s.add_argument("--role", choices=("customer", "owner"), required=True)
    s = sub.add_parser("claim")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--version", type=int, required=True)
    s.add_argument("--digest", required=True)
    s.add_argument("--attempt", required=True)
    s.add_argument("--actor", required=True)
    s = sub.add_parser("submit")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--attempt", required=True)
    s.add_argument("--actor", required=True)
    s.add_argument("--evidence", required=True, help="JSON file inside scratch directory")
    s = sub.add_parser("verify")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--attempt", required=True)
    s.add_argument("--actor", required=True)
    s = sub.add_parser("handover")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--attempt", required=True)
    s = sub.add_parser("minor-note")
    s.add_argument("--scope", choices=SCOPES, required=True)
    s.add_argument("--actor", required=True)
    s.add_argument("--kind", choices=MINOR_KINDS, required=True)
    s.add_argument("--note", required=True)
    s.add_argument("--reason", required=True)
    s = sub.add_parser("status")
    s.add_argument("--scope", choices=SCOPES, required=True)
    return p


def main(argv=None, provider=None, root=None):
    args = parser().parse_args(argv)
    root = Path(root or Path(__file__).resolve().parent.parent).resolve()
    dbpath = contained(args.db, root)
    dbpath.parent.mkdir(parents=True, exist_ok=True)
    db = connect(dbpath)
    provider = provider or DemoIdentityProvider()
    try:
        c = args.command
        if c in ("release", "major-change"):
            identity(provider, args.actor, "release_author")
            parts = tuple(contained(getattr(args, f), root).read_bytes()
                          for f in ("requirements", "prototype", "acceptance"))
            if c == "major-change":
                old = release(db, args.scope)
                if parts == (old["requirements"], old["prototype"], old["acceptance"]):
                    raise PilotError("major change requires changed release bytes")
            result = make_release(db, args.scope, args.actor, args.reason, *parts)
        elif c == "rollback":
            identity(provider, args.actor, "release_author")
            if not args.reason.strip():
                raise PilotError("rollback reason required")
            old = release(db, args.scope, args.from_version)
            result = make_release(db, args.scope, args.actor, "rollback: " + args.reason,
                                  old["requirements"], old["prototype"], old["acceptance"])
        elif c in ("confirm", "approve", "reject"):
            role = args.role if c == "reject" else ("customer" if c == "confirm" else "owner")
            result = decide(db, provider, args.scope, args.version, args.digest, args.actor,
                            role, "rejected" if c == "reject" else "approved", args.reason)
        elif c == "claim":
            result = claim(db, provider, args.scope, args.version, args.digest, args.attempt, args.actor)
        elif c == "submit":
            result = submit(db, provider, args.scope, args.attempt, args.actor,
                            contained(args.evidence, root).read_bytes())
        elif c == "verify":
            result = verify(db, provider, args.scope, args.attempt, args.actor)
        elif c == "handover":
            result = handover(db, args.scope, args.attempt)
        elif c == "minor-note":
            result = minor_note(db, provider, args.scope, args.actor, args.kind, args.note, args.reason)
        else:
            r = release(db, args.scope)
            ds = [dict(x) for x in db.execute("SELECT role,decision,actor,at FROM decisions WHERE scope=? AND version=?",
                                               (args.scope, r["version"]))]
            result = {"scope": args.scope, "version": r["version"], "digest": r["digest"],
                      "decisions": ds, "identity": "SIMULATED_LOCAL_ROLE"}
        print(json.dumps(result, sort_keys=True))
        return 0
    except (PilotError, sqlite3.Error, OSError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

