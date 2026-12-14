"""Synthetic only: one workbench and fixed provider per task. Never point to production."""
from __future__ import annotations
from contextlib import closing
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"workbench"))
from server import App, make_server, taskctl, approval_gate, pilot, HTML

class Portable(App):
    def __init__(self, runtime, mock_mcp, enable_codex=False):
        super().__init__(runtime,mock_mcp)
        self.enable_codex=enable_codex
        with closing(taskctl.connect(self.dbpath)) as con, con:
            con.execute("CREATE TABLE IF NOT EXISTS portable_engines (task_id TEXT PRIMARY KEY, engine TEXT NOT NULL)")

    def engine(self, tid):
        with closing(taskctl.connect(self.dbpath)) as con, con:
            row=con.execute("SELECT engine FROM portable_engines WHERE task_id=?",(tid,)).fetchone()
        if not row:
            raise ValueError("task has no provider binding")
        return row["engine"]

    def handle(self, action, body):
        if action=="task":
            tid=body.get("task_id","GULI-SYNTH-001")
            engine=body.get("engine","codex")
            scope=body.get("scope","FOLLOWUP")
            if engine not in ("codex","native-mcp"):
                raise ValueError("unknown isolated engine")
            if not isinstance(tid,str) or not re.fullmatch(r"GULI-SYNTH-\d{3}", tid):
                raise ValueError("synthetic task ID required")
            with closing(taskctl.connect(self.dbpath)) as con, con:
                release=pilot.release(con,scope)
                con.execute("INSERT INTO portable_engines VALUES(?,?)",(tid,engine))
            if engine=="native-mcp":
                return super().handle(action,{**body,"task_id":tid})
            fixture=self.root/(tid+"-direct-input.txt")
            fixture.write_text("Synthetic only: return exactly one JSON object. "
                               f"task_id={tid}, attempt_id=A01, status=PASS. No tools or changes.",encoding="utf-8")
            for parts in [
                ("create","--task-id",tid,"--project","SYNTH","--type","test","--title","Synthetic Codex echo only",
                 "--agent","codex-test","--executor","codex","--inputs",fixture,"--criteria",
                 "Return exact task_id, attempt_id, status=PASS and nothing else", "--allow", self.root,"--no-contract"),
                ("link-release","--task",tid,"--scope",scope,"--version",release["version"],"--digest",release["digest"]),
                ("assign","--task",tid,"--agent","codex-test","--executor","codex"),
            ]:
                result=self.command(*parts)
                if result["exit_code"]:
                    return result
            return {"task_id":tid,"engine":engine}
        if action in ("dispatch","accept"):
            tid=body["task_id"]
            engine=self.engine(tid)
            if body.get("engine",engine)!=engine:
                raise ValueError("provider is fixed for this task")
            if engine=="native-mcp":
                return super().handle(action,body)
            if action=="dispatch":
                if not self.enable_codex:
                    raise ValueError("real Codex must be explicitly enabled for synthetic test")
                return self.command("run","--task",tid)
            return self._accept_direct(tid,body.get("reviewer","independent_reviewer"))
        if action=="status":
            data=super().handle(action,body)
            with closing(taskctl.connect(self.dbpath)) as con, con:
                data["engines"]={r["task_id"]:r["engine"] for r in con.execute("SELECT * FROM portable_engines")}
            return data
        return super().handle(action,body)

    def _accept_direct(self,tid,reviewer):
        if reviewer in ("codex-test", "stub_executor"):
            raise ValueError("independent reviewer required")
        with closing(taskctl.connect(self.dbpath)) as con, con:
            task=taskctl.get_task(con,tid)
            link=approval_gate.check(con,task,"integrated",taskctl.sha256_file,taskctl.sha256_tree)
            attempt=task["attempt_id"]
            receipt_dir=self.root/"evidence"/tid/attempt
            raw=(receipt_dir/"work"/"result_from_executor.json").read_bytes()
            result=json.loads((receipt_dir/"result.json").read_text(encoding="utf-8"))
            request=json.loads((receipt_dir/"request.json").read_text(encoding="utf-8"))
            response=json.loads(raw)
            if not (result.get("executor")=="codex" and result.get("exit_code")==0 and
                    request.get("task_id")==tid and request.get("attempt_id")==attempt and
                    (response.get("task_id"),response.get("attempt_id"),response.get("status"))==(tid,attempt,"PASS")):
                raise ValueError("unmatched Codex result")
            claim=con.execute("SELECT * FROM integrated_claims WHERE task_id=? AND version=? AND attempt_id=? AND channel='run'",
                              (tid,link["version"],attempt)).fetchone()
            digest=hashlib.sha256(raw).hexdigest()
            if not claim or not any(Path(x["path"]).resolve()==(receipt_dir/"work"/"result_from_executor.json").resolve() and x["sha256"].lower()==digest
                                    for x in result.get("outputs",[])):
                raise ValueError("unmatched claim or result hash")
            checks=json.loads(pilot.require_current(con,link["scope"],link["version"],link["digest"])["acceptance"])
            if checks!={"synthetic_check":"pass"}:
                raise ValueError("this echo cannot verify other acceptance tests")
            pid=tid+":"+attempt
            evidence=json.dumps({"scope":link["scope"],"version":link["version"],"release_digest":link["digest"],
                                 "attempt":pid,"checks":{"synthetic_check":"pass"},"result_sha256":digest,
                                 "engine":"codex"},sort_keys=True).encode()
            existing=con.execute("SELECT * FROM pilot_attempts WHERE scope=? AND attempt=?",(link["scope"],pid)).fetchone()
            if existing:
                if existing["evidence"]==evidence and existing["verified_by"]:
                    return {"accepted":True,"replay":True,"engine":"codex"}
                raise ValueError("prior outcome requires review")
            ids=pilot.DemoIdentityProvider()
            pilot.claim(con,ids,link["scope"],link["version"],link["digest"],pid,"stub_executor")
            pilot.submit(con,ids,link["scope"],pid,"stub_executor",evidence)
            pilot.verify(con,ids,link["scope"],pid,reviewer)
            pilot.handover(con,link["scope"],pid)
            con.execute("UPDATE integrated_claims SET state='received', receipt_sha256=? WHERE task_id=? AND version=? AND attempt_id=?",
                        (digest,tid,link["version"],attempt))
            return {"accepted":True,"engine":"codex","replay":False,"task_id":tid,"version":link["version"]}

def make(app,port=0):
    import server
    server.HTML=HTML.replace("<h1>","<h1>可换执行器 · ").replace(
        "<label>操作",'<label>执行器 <select id="engine"><option>codex</option><option>native-mcp</option></select></label> <label>操作'
    ).replace("body:document.querySelector('#body').value", "body:JSON.stringify(a==='task'?{...JSON.parse(document.querySelector('#body').value),engine:document.querySelector('#engine').value}:JSON.parse(document.querySelector('#body').value))")
    # The API accepts engine in the JSON request for task creation; subsequent operations use the bound engine.
    return make_server(app,port)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--runtime-root",required=True)
    p.add_argument("--isolated-mcp",default="http://127.0.0.1:1/mcp")
    p.add_argument("--enable-real-codex-for-echo",action="store_true")
    a=p.parse_args()
    http=make(Portable(Path(a.runtime_root),a.isolated_mcp,a.enable_real_codex_for_echo))
    print(f"http://127.0.0.1:{http.server_port}",flush=True)
    http.serve_forever()

