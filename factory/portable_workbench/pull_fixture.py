"""Local protocol fixture, not an HTTP service or a production credential system.

SQLite is the same authority used by Portable. No other database or approval list.
"""
from contextlib import closing, contextmanager
import hashlib
import hmac
import os
import re
import secrets
import time
from server_portable import taskctl, pilot


class Pull:
    def __init__(self, db, runner_key, runner_id="fixture-win-01", clock=time.time):
        self.db=db
        self.runner_id=runner_id
        self.key=hashlib.sha256(runner_key.encode()).digest()
        self.clock=clock
        with closing(pilot.connect(db)) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS pull_v1(
              task_id TEXT NOT NULL, scope TEXT NOT NULL, version INTEGER NOT NULL,
              digest TEXT NOT NULL, attempt TEXT NOT NULL, engine TEXT NOT NULL,
              state TEXT NOT NULL, lease_hash TEXT, deadline INTEGER, proof TEXT,
              PRIMARY KEY(task_id,version))""")

    @contextmanager
    def transaction(self):
        with closing(pilot.connect(self.db)) as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
            except Exception:
                con.rollback()
                raise
            else:
                con.commit()

    def _runner(self, key):
        if not isinstance(key,str) or not hmac.compare_digest(hashlib.sha256(key.encode()).digest(),self.key):
            raise PermissionError("runner credential required")

    def _active(self, con, row):
        rel=pilot.require_current(con,row["scope"],row["version"],row["digest"])
        pilot.approvals(con,rel)
        task=taskctl.get_task(con,row["task_id"])
        if task["attempt_id"]!=row["attempt"]:
            raise ValueError("attempt is no longer current")
        for p,expected in task["input_hashes"].items():
            from pathlib import Path
            obj=Path(p)
            actual=taskctl.sha256_file(obj) if obj.is_file() else taskctl.sha256_tree(obj)
            if actual!=expected:
                raise ValueError("task input has changed")

    def enqueue(self, tid):
        # Internal method to call only from the authenticated owner API in a future Site.
        with self.transaction() as con:
            row=con.execute("""SELECT l.task_id,l.scope,l.version,l.digest,t.attempt_id AS attempt,e.engine
            FROM approval_links l JOIN tasks t USING(task_id) JOIN portable_engines e USING(task_id)
            WHERE l.task_id=?""",(tid,)).fetchone()
            if not row: raise ValueError("task must have bound provider and release")
            self._active(con,row)
            con.execute("""INSERT INTO pull_v1 (task_id,scope,version,digest,attempt,engine,state)
              VALUES(?,?,?,?,?,?,'queued') ON CONFLICT(task_id,version) DO NOTHING""",tuple(row))
            job=con.execute("SELECT state,attempt,engine FROM pull_v1 WHERE task_id=? AND version=?",(tid,row["version"])).fetchone()
            if (job["attempt"],job["engine"])!=(row["attempt"],row["engine"]):
                raise ValueError("existing ticket needs reconciliation")
            return job["state"]

    def claim(self,key):
        self._runner(key)
        with self.transaction() as con:
            con.execute("""UPDATE pull_v1 SET state='needs_reconcile' 
             WHERE state='claimed' AND deadline <= ?""",(int(self.clock()),))
            for row in con.execute("SELECT * FROM pull_v1 WHERE state='queued' ORDER BY rowid").fetchall():
                try:
                    self._active(con,row)
                except (pilot.PilotError,ValueError,OSError):
                    con.execute("UPDATE pull_v1 SET state='stale' WHERE task_id=? AND version=?",(row["task_id"],row["version"]))
                    continue
                lease=secrets.token_hex(24)
                con.execute("""UPDATE pull_v1 SET state='claimed',lease_hash=?,deadline=?
                   WHERE task_id=? AND version=?""",(hashlib.sha256(lease.encode()).hexdigest(),int(self.clock())+120,row["task_id"],row["version"]))
                return {**{n:row[n] for n in ("task_id","attempt","version","digest","engine")}, "lease":lease}
        return None

    def receipt(self,key,envelope,proof):
        self._runner(key)
        if not isinstance(proof,str) or not re.fullmatch(r"[a-f0-9]{64}",proof):
            raise ValueError("receipt needs SHA-256 artifact reference")
        with self.transaction() as con:
            row=con.execute("SELECT * FROM pull_v1 WHERE task_id=? AND version=?",(envelope["task_id"],envelope["version"])).fetchone()
            if not row or any(envelope[n]!=row[n] for n in ("attempt","digest","engine")):
                raise ValueError("receipt is not for original job")
            keyhash=hashlib.sha256(envelope["lease"].encode()).hexdigest()
            if not hmac.compare_digest(row["lease_hash"] or "",keyhash):
                raise PermissionError("wrong claiming lease")
            self._active(con,row)
            if row["state"]=="received" and row["proof"]==proof:
                return "replay"
            if row["state"]!="claimed" or row["deadline"]<=int(self.clock()):
                raise ValueError("late, conflicting or uncertain receipt needs manual reconciliation")
            con.execute("UPDATE pull_v1 SET state='received',proof=? WHERE task_id=? AND version=?",(proof,row["task_id"],row["version"]))
            return "received_unreviewed"

