import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from server import App, make_server, ROOT


class Stub(BaseHTTPRequestHandler):
    sends = 0
    bad = None
    sent = None

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = data.get("params", {}).get("name")
        args = data.get("params", {}).get("arguments", {})
        if method == "send_to_group":
            type(self).sends += 1
            type(self).sent = args["text"]
            payload = {"after": 1}
        elif method == "wait_for_reply":
            text = type(self).sent
            import re
            tid = re.search(r"task_id=(GULI-SYNTH-\d{3})", text).group(1)
            attempt = re.search(r"attempt_id=(A\d{2})", text).group(1)
            version = int(re.search(r"version=(\d+)", text).group(1))
            digest = re.search(r"release_digest=([0-9a-f]{64})", text).group(1)
            rec = {"task_id": tid, "attempt_id": attempt, "scope": "FOLLOWUP", "version": version,
                   "release_digest": digest, "status": "PASS", "checks": {"synthetic_check": "pass"}}
            if type(self).bad:
                rec.update(type(self).bad)
            payload = {"messages": [{"kind": "bot", "from": "stub-agent", "time": int(time.time()*1000),
                                      "text": json.dumps(rec)}]}
        else:
            payload = {"messages": []}
        response = json.dumps({"jsonrpc": "2.0", "id": data["id"], "result": {"content": [
            {"type": "text", "text": json.dumps(payload)}]}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, *_):
        pass


class Flow(unittest.TestCase):
    def setUp(self):
        Stub.sends = 0
        Stub.bad = None
        Stub.sent = None
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.stub = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        self.addCleanup(self.stub.server_close)
        self.addCleanup(self.stub.shutdown)
        threading.Thread(target=self.stub.serve_forever, daemon=True).start()
        app = App(Path(self.tmp.name), f"http://127.0.0.1:{self.stub.server_port}/mcp")
        self.app = app
        self.web = make_server(app)
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.web.server_port}"

    def api(self, action, body=None, origin=None):
        if body is None:
            with urllib.request.urlopen(self.base + "/api/status") as r:
                return r.status, json.load(r)
        raw = json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "X-Guli-Workbench": "local"}
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(self.base + "/api/" + action, raw, headers, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def release_task(self, tid):
        self.assertEqual(self.api("release", {})[0], 200)
        self.assertEqual(self.api("task", {"task_id": tid})[0], 200)

    def approve(self):
        self.assertEqual(self.api("confirm", {})[0], 200)
        self.assertEqual(self.api("approve", {})[0], 200)

    def test_full_browser_api_cli_stub_receipt_acceptance(self):
        tid = "GULI-SYNTH-001"
        self.release_task(tid)
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 0)
        self.approve()
        status, result = self.api("dispatch", {"task_id": tid})
        self.assertEqual((status, result["exit_code"]), (200, 0), result)
        self.assertEqual(Stub.sends, 1)
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)
        self.assertEqual(self.api("accept", {"task_id": tid, "reviewer": "stub_executor"})[0], 409)
        status, accepted = self.api("accept", {"task_id": tid, "reviewer": "independent_reviewer"})
        self.assertEqual(status, 200, accepted)
        self.assertTrue(accepted["accepted"])
        self.assertTrue(self.api("accept", {"task_id": tid})[1]["replay"])
        _, state = self.api("status")
        self.assertEqual(len(state["claims"]), 1)
        self.assertEqual(len(state["accepted"]), 1)
        self.assertEqual(len(state["receipts"]), 1)
        self.assertTrue(state["receipts"][0]["bound"])
        self.assertEqual(state["tasks"][0]["execution_status"], "VERIFIED")
        self.assertEqual(state["accepted"][0]["verified_by"], "independent_reviewer")
        self.assertEqual(self.api("major-change", {"requirements": "synthetic v2"})[0], 200)
        self.assertEqual(self.api("accept", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)
        self.assertFalse(self.api("status")[1]["accepted"][0]["current"])

    def test_wrong_task_attempt_and_origin(self):
        tid = "GULI-SYNTH-002"
        self.release_task(tid)
        self.approve()
        self.assertEqual(self.api("dispatch", {"task_id": tid}, "http://evil.invalid")[0], 403)
        self.assertEqual(Stub.sends, 0)
        Stub.bad = {"task_id": "GULI-SYNTH-999"}
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)
        self.assertEqual(self.api("accept", {"task_id": tid})[0], 409)
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)

    def test_wrong_attempt_receipt_and_retry_cannot_resend(self):
        tid = "GULI-SYNTH-003"
        self.release_task(tid)
        self.approve()
        Stub.bad = {"attempt_id": "A99"}
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)
        self.assertEqual(self.app.command("fail", "--task", tid, "--kind", "provider")["exit_code"], 0)
        self.assertEqual(self.app.command("retry", "--task", tid)["exit_code"], 0)
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 1)
        self.assertEqual(self.api("accept", {"task_id": tid})[0], 409)

    def test_unlinked_and_unapproved_run_blocked(self):
        tid = "GULI-SYNTH-004"
        self.api("release", {})
        fixture = self.app.root / "unlinked.txt"
        fixture.write_text("synthetic", encoding="utf-8")
        self.assertEqual(self.app.command("create", "--task-id", tid, "--project", "SYNTH",
                                          "--type", "code", "--title", "synthetic", "--agent", "stub-agent",
                                          "--executor", "mock", "--inputs", fixture, "--criteria", "pass",
                                          "--no-contract")["exit_code"], 0)
        self.assertEqual(self.app.command("assign", "--task", tid, "--agent", "stub-agent",
                                          "--executor", "mock")["exit_code"], 0)
        self.assertEqual(self.app.command("run", "--task", tid)["exit_code"], 1)
        self.assertEqual(Stub.sends, 0)
        _, state = self.api("status")
        r = state["releases"][0]
        self.assertEqual(self.app.command("link-release", "--task", tid, "--scope", "FOLLOWUP",
                                          "--version", r["version"], "--digest", r["digest"])["exit_code"], 0)
        self.assertEqual(self.app.command("run", "--task", tid)["exit_code"], 1)
        self.assertEqual(Stub.sends, 0)

    def test_unrelated_scope_unchanged(self):
        self.assertEqual(self.api("release", {"scope": "CONTACTS"})[0], 200)
        self.assertEqual(self.api("confirm", {"scope": "CONTACTS"})[0], 200)
        self.assertEqual(self.api("approve", {"scope": "CONTACTS"})[0], 200)
        self.assertEqual(self.api("release", {"scope": "FOLLOWUP"})[0], 200)
        self.assertEqual(self.api("major-change", {"scope": "FOLLOWUP", "requirements": "changed"})[0], 200)
        _, state = self.api("status")
        contacts = next(r for r in state["releases"] if r["scope"] == "CONTACTS")
        self.assertEqual(len(contacts["decisions"]), 2)

    def test_input_drift_and_parallel_duplicate_dispatch(self):
        tid = "GULI-SYNTH-005"
        self.release_task(tid)
        self.approve()
        fixture = self.app.root / f"{tid}-input.txt"
        fixture.write_text("changed synthetic bytes", encoding="utf-8")
        self.assertEqual(self.api("dispatch", {"task_id": tid})[0], 409)
        self.assertEqual(Stub.sends, 0)
        fixture.write_text("synthetic fixture for " + tid, encoding="utf-8")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.api("dispatch", {"task_id": tid})[0], range(2)))
        self.assertEqual(sorted(results), [200, 409])
        self.assertEqual(Stub.sends, 1)


if __name__ == "__main__":
    unittest.main()
