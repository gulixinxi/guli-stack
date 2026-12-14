"""Offline loopback workbench candidate. All identities and data are synthetic."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pilot" / "approval_pilot"))
sys.path.insert(0, str(ROOT / "scripts"))
import pilot  # noqa: E402
import taskctl  # noqa: E402
import approval_gate  # noqa: E402

HTML = """<!doctype html><meta charset='utf-8'><title>Guli Workbench · isolated</title>
<h1>Guli Workbench · 隔离测试</h1><p>全部身份为 SIMULATED_LOCAL_ROLE；仅合成资料与 localhost MCP stub。</p>
<label>操作 <select id='action'><option>release</option><option>confirm</option><option>approve</option><option>task</option><option>dispatch</option><option>accept</option><option>major-change</option></select></label>
<p>JSON 参数</p><textarea id='body' rows='12' cols='85'>{"scope":"FOLLOWUP"}</textarea><p><button onclick='go()'>执行</button> <button onclick='status()'>刷新状态</button></p><pre id='out'></pre>
<script>async function go(){let a=document.querySelector('#action').value;try{let r=await fetch('/api/'+a,{method:'POST',headers:{'Content-Type':'application/json','X-Guli-Workbench':'local'},body:document.querySelector('#body').value});document.querySelector('#out').textContent=JSON.stringify(await r.json(),null,2)}catch(e){document.querySelector('#out').textContent=String(e)}}async function status(){let r=await fetch('/api/status');document.querySelector('#out').textContent=JSON.stringify(await r.json(),null,2)}</script>"""


class App:
    def __init__(self, root: Path, endpoint: str):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_relative_to(ROOT):
            raise ValueError("runtime root must be inside scratch directory")
        u = urlparse(endpoint)
        if u.scheme != "http" or u.hostname != "127.0.0.1" or not u.port or u.path != "/mcp":
            raise ValueError("MCP endpoint must be explicit http://127.0.0.1:<port>/mcp stub")
        self.endpoint = endpoint
        self.dbpath = self.root / "integration.sqlite"
        self.token = uuid.uuid4().hex
        self.db = pilot.connect(self.dbpath)
        taskctl.init_db(self.db)
        self.db.close()

    def dbconn(self):
        return pilot.connect(self.dbpath)

    def command(self, *parts):
        env = os.environ.copy()
        env.update(GULI_EVIDENCE_ROOT=str(self.root / "evidence"), GULI_MCP_ENDPOINT=self.endpoint,
                   GULI_MCP_TOKEN=self.token)
        cmd = [sys.executable, "-B", str(ROOT / "scripts" / "taskctl.py"),
               "--db", str(self.dbpath), "--approval-profile", "integrated", *map(str, parts)]
        p = subprocess.run(cmd, cwd=self.root, env=env, text=True, capture_output=True, timeout=30)
        return {"exit_code": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}

    def handle(self, action, body):
        db = self.dbconn()
        try:
            scope = body.get("scope", "FOLLOWUP")
            if action in ("release", "major-change"):
                req = body.get("requirements", "synthetic requirement v1").encode()
                proto = body.get("prototype", "<p>synthetic prototype</p>").encode()
                acc = json.dumps(body.get("acceptance", {"synthetic_check": "pass"}), sort_keys=True).encode()
                if action == "major-change":
                    old = pilot.release(db, scope)
                    if (req, proto, acc) == (old["requirements"], old["prototype"], old["acceptance"]):
                        raise ValueError("major change must change bytes")
                return pilot.make_release(db, scope, "demo_author", "synthetic candidate", req, proto, acc)
            if action in ("confirm", "approve"):
                r = pilot.release(db, scope)
                role = "customer" if action == "confirm" else "owner"
                actor = body.get("actor", "demo_customer" if role == "customer" else "demo_owner")
                return pilot.decide(db, pilot.DemoIdentityProvider(), scope, r["version"], r["digest"],
                                    actor, role, "approved", "simulated local approval")
            if action == "task":
                r = pilot.release(db, scope)
                tid = body.get("task_id", "GULI-SYNTH-001")
                if not taskctl.TASK_ID_RE.fullmatch(tid) or not tid.startswith("GULI-SYNTH-"):
                    raise ValueError("synthetic task_id required")
                fixture = self.root / f"{tid}-input.txt"
                fixture.write_text("synthetic fixture for " + tid, encoding="utf-8")
                result = self.command("create", "--task-id", tid, "--project", "SYNTH", "--type", "code",
                                      "--title", "synthetic approved task", "--agent", "stub-agent",
                                      "--executor", "mock", "--inputs", fixture, "--criteria", "synthetic_check pass",
                                      "--allow", self.root, "--no-contract")
                if result["exit_code"]:
                    return result
                linked = self.command("link-release", "--task", tid, "--scope", scope,
                                      "--version", r["version"], "--digest", r["digest"])
                assigned = self.command("assign", "--task", tid, "--agent", "stub-agent", "--executor", "mock")
                return {"create": result, "link": linked, "assign": assigned, "task_id": tid}
            if action == "dispatch":
                return self.command("dispatch", "--task", body["task_id"], "--group", "SYNTH-LOCAL",
                                    "--wait", "0", "--polls", "1")
            if action == "accept":
                tid = body["task_id"]
                reviewer = body.get("reviewer", "demo_reviewer")
                if reviewer == "stub_executor":
                    raise ValueError("independent reviewer required")
                task = taskctl.get_task(db, tid)
                link = approval_gate.check(db, task, "integrated", taskctl.sha256_file, taskctl.sha256_tree)
                attempt = task["attempt_id"]
                receipt_path = self.root / "evidence" / tid / attempt / "relay.json"
                relay = json.loads(receipt_path.read_text(encoding="utf-8"))
                rec = approval_gate.receipt(relay["reply_text"], task, link)
                claim = db.execute("SELECT * FROM integrated_claims WHERE task_id=? AND version=? AND attempt_id=?",
                                   (tid, link["version"], attempt)).fetchone()
                if not claim or claim["state"] != "received" or claim["receipt_sha256"] != hashlib.sha256(relay["reply_text"].encode()).hexdigest():
                    raise ValueError("receipt is not bound to a received dispatch claim")
                expected = json.loads(pilot.require_current(db, link["scope"], link["version"], link["digest"])["acceptance"])
                if rec["checks"] != expected:
                    raise ValueError("receipt checks differ from exact release acceptance")
                pilot_attempt = tid + ":" + attempt
                evidence = json.dumps({"scope": link["scope"], "version": link["version"],
                                       "release_digest": link["digest"], "attempt": pilot_attempt,
                                       "checks": rec["checks"]}, sort_keys=True).encode()
                existing = db.execute("SELECT * FROM pilot_attempts WHERE scope=? AND attempt=?",
                                      (link["scope"], pilot_attempt)).fetchone()
                if existing:
                    if existing["evidence"] == evidence and existing["verified_by"]:
                        return {"accepted": True, "replay": True, "reviewer": existing["verified_by"]}
                    raise ValueError("attempt already submitted with different or incomplete evidence")
                if task["execution_status"] == "RUNNING":
                    completed = self.command("complete", "--task", tid, "--relay")
                    if completed["exit_code"]:
                        raise ValueError("factory complete failed: " + completed["stderr"])
                    verified = self.command("verify", "--task", tid)
                    if verified["exit_code"]:
                        raise ValueError("factory verify failed: " + verified["stderr"])
                elif task["execution_status"] != "VERIFIED":
                    raise ValueError("factory task not ready for acceptance")
                pilot.claim(db, pilot.DemoIdentityProvider(), link["scope"], link["version"], link["digest"],
                            pilot_attempt, "stub_executor")
                pilot.submit(db, pilot.DemoIdentityProvider(), link["scope"], pilot_attempt,
                             "stub_executor", evidence)
                pilot.verify(db, pilot.DemoIdentityProvider(), link["scope"], pilot_attempt, reviewer)
                pilot.handover(db, link["scope"], pilot_attempt)
                return {"accepted": True, "replay": False, "reviewer": reviewer,
                        "task_id": tid, "attempt_id": attempt, "version": link["version"]}
            if action == "status":
                releases = []
                for x in db.execute("SELECT scope,version FROM current_release"):
                    r = pilot.release(db, x["scope"])
                    releases.append({"scope": r["scope"], "version": r["version"], "digest": r["digest"],
                                     "decisions": [dict(d) for d in db.execute(
                                         "SELECT role,decision,actor FROM decisions WHERE scope=? AND version=?",
                                         (r["scope"], r["version"]))]})
                tasks = [dict(t) for t in db.execute("SELECT task_id,attempt_id,execution_status FROM tasks")]
                claims = [dict(c) for c in db.execute("SELECT * FROM integrated_claims")]
                receipts = []
                for c in claims:
                    path = self.root / "evidence" / c["task_id"] / c["attempt_id"] / "relay.json"
                    if path.is_file():
                        relay = json.loads(path.read_text(encoding="utf-8"))
                        receipts.append({"task_id": c["task_id"], "attempt_id": c["attempt_id"],
                                         "version": c["version"], "reply_from": relay.get("reply_from"),
                                         "receipt_sha256": c["receipt_sha256"],
                                         "bound": c["state"] == "received" and c["receipt_sha256"] == hashlib.sha256(relay.get("reply_text", "").encode()).hexdigest()})
                current = {r["scope"]: r for r in releases}
                accepted = []
                for a in db.execute("SELECT scope,attempt,version,digest,verified_by,handover_at "
                                    "FROM pilot_attempts WHERE verified_at IS NOT NULL"):
                    row = dict(a)
                    row["current"] = bool(current.get(row["scope"]) and
                                          row["version"] == current[row["scope"]]["version"] and
                                          row["digest"] == current[row["scope"]]["digest"])
                    accepted.append(row)
                return {"releases": releases, "tasks": tasks, "claims": claims, "receipts": receipts,
                        "accepted": accepted,
                        "identity": "SIMULATED_LOCAL_ROLE"}
            raise ValueError("unknown action")
        finally:
            db.close()


def make_server(app: App, port=0):
    class Handler(BaseHTTPRequestHandler):
        def _guard(self):
            host = self.headers.get("Host", "")
            if host != f"127.0.0.1:{self.server.server_port}":
                return False
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return False
            origin = self.headers.get("Origin")
            return origin is None or origin == f"http://{host}"

        def _send(self, status, value, kind="application/json"):
            data = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline' 'self'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._guard():
                return self._send(403, {"error": "origin/host rejected"})
            if self.path == "/":
                return self._send(200, HTML.encode(), "text/html")
            if self.path == "/api/status":
                return self._send(200, app.handle("status", {}))
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._guard() or self.headers.get("X-Guli-Workbench") != "local" or \
               self.headers.get("Content-Type") != "application/json":
                return self._send(403, {"error": "same-origin JSON request required"})
            if not self.path.startswith("/api/"):
                return self._send(404, {"error": "not found"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size < 2 or size > 65536:
                    raise ValueError("invalid body size")
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("JSON object required")
                result = app.handle(self.path[5:], body)
                self._send(200 if result.get("exit_code", 0) == 0 else 409, result)
            except (ValueError, KeyError, OSError, sqlite3.Error, pilot.PilotError, json.JSONDecodeError) as exc:
                self._send(409, {"error": str(exc)})

        def log_message(self, *_):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--runtime-root", required=True)
    p.add_argument("--stub-endpoint", required=True)
    p.add_argument("--port", type=int, default=0)
    a = p.parse_args()
    server = make_server(App(Path(a.runtime_root), a.stub_endpoint), a.port)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()

