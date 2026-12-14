import json, os, time, uuid
import zstandard

STATE = r"C:\Users\Administrator\.dsh\bot\state.json"
BACKUP = r"D:\guli\backups\dsh-preclean-20261126-084633\state-before.json"
MCP = r"C:\Users\Administrator\.dsh\bot\mcp.json"
SESSIONS = r"C:\Users\Administrator\.dsh\sessions\--C-Users-Administrator-.dsh-bot-workspace--"
CWD = r"C:\Users\Administrator\.dsh\bot\workspace"

with open(BACKUP, encoding="utf-8") as f:
    state = json.load(f)

for key in [
    "exchanges", "exchangeTurns", "works", "requests", "questions",
    "views", "closedCards", "abandonedWorks", "secretRequests",
    "roomBatches", "rooms", "privateArchives", "agents",
]:
    if isinstance(state.get(key), dict):
        state[key] = {}
    elif isinstance(state.get(key), list):
        state[key] = []

if isinstance(state.get("localAgents"), dict):
    state["localAgents"]["sessions"] = {}
if isinstance(state.get("sessionModelSelections"), dict):
    state["sessionModelSelections"] = {}

os.makedirs(SESSIONS, exist_ok=True)

now_ms = int(time.time() * 1000)
for bot in state["bots"].values():
    sid = "session-" + str(uuid.uuid4())
    bot["sessionId"] = sid
    bot["segments"] = []
    lines = [
        {"type": "session", "version": 4, "id": sid, "createdAt": now_ms,
         "cwd": CWD, "isSeeded": False, "delegationDepth": 0,
         "agentPreset": "standard"},
        {"type": "permission/preset", "seq": 0, "time": now_ms,
         "data": {"preset": "workspace-write"}},
        {"type": "sandbox/mode", "seq": 1, "time": now_ms,
         "data": {"mode": "workspace-write"}},
        {"type": "approval/policy", "seq": 2, "time": now_ms,
         "data": {"policy": "ask"}},
        {"type": "session/end-seed", "seq": 3, "time": now_ms, "data": {}},
    ]
    raw = ("\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in lines) + "\n").encode("utf-8")
    comp = zstandard.ZstdCompressor(level=10).compress(raw)
    d = os.path.join(SESSIONS, sid)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "session.v4.jsonl.zstd"), "wb") as f:
        f.write(comp)

with open(STATE, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)

with open(MCP, encoding="utf-8") as f:
    mcp = json.load(f)
mcp["clients"] = []
with open(MCP, "w", encoding="utf-8") as f:
    json.dump(mcp, f, ensure_ascii=False, indent=2)

print("bots=", [(b["name"], b["role"], b["sessionId"]) for b in state["bots"].values()])
print("rooms=", len(state["rooms"]), "requests=", len(state["requests"]))
