import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import uuid

base = Path(__file__).parent
data = base / "sample-review"
db = data / ("demo-" + uuid.uuid4().hex[:8] + ".sqlite")
checks = {
    "followup-v1": {"F01": "pass", "F02": "pass", "F03": "pass"},
    "followup-v2": {"F01": "pass", "F02": "pass", "F03": "pass", "F04": "pass", "F05": "pass"},
    "contacts-v1": {"C01": "pass"},
}
count = 0
def run(cmd, scope, **kwargs):
    args = [sys.executable, "-B", str(base / "approval_pilot" / "pilot.py"), "--db", str(db), cmd, "--scope", scope]
    for key, v in kwargs.items():
        args += ["--" + key.replace("_", "-"), str(v)]
    return subprocess.run(args, capture_output=True, encoding="utf-8")
def check(label, result, err=None):
    global count
    if err is None:
        assert result.returncode == 0, (label, result.stderr)
        ret = json.loads(result.stdout)
    else:
        assert result.returncode == 1 and err in result.stderr, (label, result.returncode, result.stderr)
        ret = None
    count += 1
    print("PASS", label)
    return ret
def publish(tag, scope, cmd="release"):
    prefix = data / tag
    ac = prefix.with_suffix(".json")
    ac.write_text(json.dumps(checks[tag]), encoding="utf-8")
    return check(tag + " published", run(cmd, scope, actor="demo-pm", reason="synthetic", requirements=prefix.with_suffix(".md"), prototype=prefix.with_suffix(".html"), acceptance=ac))
def decision(cmd, row, actor, **kwargs):
    return run(cmd, row["scope"], version=row["version"], digest=row["digest"], actor=actor, reason="synthetic", **kwargs)
def take(row, attempt, actor="demo-dev"):
    return run("claim", row["scope"], version=row["version"], digest=row["digest"], attempt=attempt, actor=actor)
def attempt(cmd, scope="FOLLOWUP", id="FU-2", **kw):
    return run(cmd, scope, attempt=id, **kw)
v1 = publish("followup-v1", "FOLLOWUP")
ct = publish("contacts-v1", "CONTACTS")
check("owner cannot go first", decision("approve", v1, "qingchun-demo"), "customer must confirm")
check("draft cannot be claimed", take(v1, "FU-1"), "both exact-release approvals")
check("customer confirms V1", decision("confirm", v1, "demo-customer"))
check("single approval cannot launch", take(v1, "FU-1"), "both exact-release approvals")
check("same signer cannot approve both", decision("approve", v1, "demo-customer"), "owner must differ")
check("owner approves V1", decision("approve", v1, "qingchun-demo"))
check("V1 claimed", take(v1, "FU-1"))
check("duplicate claim rejected", take(v1, "FU-1"), "already claimed")
check("contacts customer approves", decision("confirm", ct, "demo-customer"))
check("contacts owner approves", decision("approve", ct, "qingchun-demo"))
v2 = publish("followup-v2", "FOLLOWUP", "major-change")
check("old approval card rejected", decision("approve", v1, "qingchun-demo"), "stale")
check("affected scope paused", take(v2, "FU-2"), "both exact-release approvals")
check("unaffected scope can still work", take(ct, "CT-1"))
check("latest customer confirmation", decision("confirm", v2, "demo-customer"))
check("latest owner approval", decision("approve", v2, "qingchun-demo"))
check("minor note recorded", run("minor-note", "FOLLOWUP", actor="demo-pm", kind="administrative_note", note="Reference name only", reason="typo"))
with ThreadPoolExecutor(max_workers=2) as pool:
    race = list(pool.map(lambda actor: take(v2, "FU-2", actor), ("demo-dev", "demo-dev-alt")))
winner = next(actor for ret, actor in zip(race, ("demo-dev", "demo-dev-alt")) if ret.returncode == 0)
assert sorted(x.returncode for x in race) == [0, 1]
check("concurrent claim has one winner", next(x for x in race if x.returncode == 0))
check("concurrent duplicate rejected", next(x for x in race if x.returncode != 0), "already claimed")
ep = data / (db.stem + "-evidence.json")
ep.write_text(json.dumps({"scope": "FOLLOWUP", "version": v2["version"], "release_digest": v2["digest"], "attempt": "FU-2", "checks": checks["followup-v2"]}), encoding="utf-8")
check("stale attempt cannot submit", attempt("submit", id="FU-1", actor="demo-dev", evidence=ep), "stale")
check("current evidence recorded", attempt("submit", actor=winner, evidence=ep))
check("executor cannot self-verify", attempt("verify", actor=winner), "independent verifier")
check("unverified handover rejected", attempt("handover"), "independently verified")
check("separate verifier signs", attempt("verify", actor="demo-qa"))
check("verified V2 handover", attempt("handover"))
print(f"RESULT: {count}/{count} PASS, all synthetic. DB: {db.name}")
