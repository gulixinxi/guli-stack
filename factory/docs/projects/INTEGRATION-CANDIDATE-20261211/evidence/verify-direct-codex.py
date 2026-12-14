import json, os, pathlib, sys, uuid
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root/"workbench"))
from server import App
run=root/"provider-comparison"/("factory-codex-"+uuid.uuid4().hex[:8])
os.environ["GULI_CODEX_MODEL"]="gpt-6-sol"
os.environ["GULI_CODEX_EFFORT"]="low"
os.environ["GULI_CODEX_TIMEOUT"]="22"
app=App(run,"http://127.0.0.1:1/mcp")
def must(command):
    if command["exit_code"]!=0: raise RuntimeError(command)
    return command
r=app.handle("release",{})
f=run/"synthetic-input.txt"
task="GULI-SYNTH-082"
f.write_text('This is a synthetic receipt-only test. Return exactly one JSON object with task_id equal to GULI-SYNTH-082, attempt_id equal to A01, and status equal to PASS. No tools or other files.',encoding="utf-8")
must(app.command("create","--task-id",task,"--project","SYNTH","--type","test","--title","Synthetic receipt only. No actions.","--agent","codex-test","--executor","codex","--inputs",f,"--criteria","Return task_id, attempt_id and status; no tools.","--allow",run,"--no-contract"))
must(app.command("link-release","--task",task,"--scope","FOLLOWUP","--version",r["version"],"--digest",r["digest"]))
must(app.command("assign","--task",task,"--agent","codex-test","--executor","codex"))
assert app.command("run","--task",task)["exit_code"]!=0
assert not app.handle("status",{})["claims"]
assert not (run/"evidence"/task/"A01"/"result.json").exists()
app.handle("confirm",{});app.handle("approve",{})
must(app.command("run","--task",task))
payload=json.loads((run/"evidence"/task/"A01"/"work"/"result_from_executor.json").read_text(encoding="utf-8"))
assert (payload.get("task_id"),payload.get("attempt_id"),payload.get("status"))==(task,"A01","PASS"),payload
assert app.command("run","--task",task)["exit_code"]!=0
state=app.handle("status",{})
assert len(state["claims"])==1
print("PASS version gate -> taskctl run -> real local Codex read-only -> task/attempt result (no DSH)")
print(run)

