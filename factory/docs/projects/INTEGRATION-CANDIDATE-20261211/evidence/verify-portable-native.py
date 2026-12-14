import os, json, pathlib, secrets, subprocess, sys, tempfile, threading, urllib.request, urllib.error
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root/"portable_workbench"))
from server_portable import Portable,make_server
env=dict(os.environ)
token=secrets.token_hex(16)
env["GULI_TEST_NATIVE_TOKEN"]=token
env["GULI_TEST_NATIVE_BOT_NAME"]="stub-agent"
env["GULI_TEST_NATIVE_MCP_MODULE"]=str(pathlib.Path.home()/".dsh/profiles/desktop/node_modules/ds-bot/src/host/mcp-server.js")
proc=subprocess.Popen(["node",str(root/"native-bot-sandbox.mjs")],env=env,text=True,encoding="utf-8",stdin=subprocess.PIPE,stdout=subprocess.PIPE)
try:
  first=json.loads(proc.stdout.readline())
  assert first["event"]=="ready"
  with tempfile.TemporaryDirectory(dir=root) as temp:
    app=Portable(pathlib.Path(temp),first["endpoint"])
    app.token=token
    server=make_server(app)
    worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
    try:
      base=f"http://127.0.0.1:{server.server_port}"
      def api(action,args,expected):
        req=urllib.request.Request(base+"/api/"+action,data=json.dumps(args).encode(),headers={"content-type":"application/json","X-Guli-Workbench":"local"},method="POST")
        try:
          with urllib.request.urlopen(req,timeout=45) as r: status, out=r.status,json.load(r)
        except urllib.error.HTTPError as e: status,out=e.code,json.load(e)
        assert status==expected,(action,status,out)
        return out
      task={"task_id":"GULI-SYNTH-081","engine":"native-mcp"}
      api("release",{},200);api("task",task,200)
      api("dispatch",task,409)
      api("confirm",{},200);api("approve",{},200)
      api("dispatch",{**task,"engine":"codex"},409)
      sent=api("dispatch",task,200)
      assert sent["exit_code"]==0, sent
      api("dispatch",task,409)
      api("accept",{**task,"reviewer":"stub_executor"},409)
      assert api("accept",{**task,"reviewer":"independent_reviewer"},200)["accepted"]
      api("major-change",{"requirements":"synthetic updated export"},200)
      api("accept",task,409)
    finally:
      server.shutdown();server.server_close();worker.join(timeout=2)
  proc.stdin.close()
  rows=[json.loads(s) for s in proc.stdout if s.strip()]
  assert proc.wait(timeout=10)==0
  assert len(rows)==1 and rows[0]["sent"]==1 and rows[0]["task_id"]=="GULI-SYNTH-081",rows
  print("PASS workbench API -> taskctl -> installed DS Bot native MCP HTTP -> isolated synthetic reply -> independent acceptance, with exactly one observed send")
finally:
  if proc.poll() is None: proc.kill();proc.wait(timeout=5)

