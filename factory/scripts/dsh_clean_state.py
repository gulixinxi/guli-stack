import json
import time
import uuid
from copy import deepcopy
from datetime import datetime
from pathlib import Path

DSH = Path(r"C:\Users\Administrator\.dsh")
STATE = DSH / "bot" / "state.json"
MCP = DSH / "bot" / "mcp.json"
BOTS_JSON = Path(r"D:\guli\projects\guli-factory\docs\agents\bots.json")
BACKUP = Path(r"D:\guli\backups\dsh-clean-20261126")
FACTORY = r"D:\guli\projects\guli-factory"
SECTION = "sec-20db3d52"

BACKUP.mkdir(parents=True, exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

if not (BACKUP / f"state-before-clean-{stamp}.json").exists():
    (BACKUP / f"state-before-clean-{stamp}.json").write_text(STATE.read_text(encoding="utf-8"), encoding="utf-8")

state = json.loads(STATE.read_text(encoding="utf-8"))
old = state["bots"]
main_id = state["mainBotIds"][0]

planner_old = old["session-3f49df76-6b78-4781-9820-e5e6ab015dda"]
exec_old = old["session-44ba8e11-2d36-456b-9813-466b856ecf04"]
review_old = old["session-1d0c6730-1f6e-4580-ae6a-8a9c68c5ba18"]

def new_id():
    return "session-" + str(uuid.uuid4())

def fresh(template, name, role, instructions, color=None):
    bot = deepcopy(template)
    bot["id"] = new_id()
    bot["name"] = name
    bot["role"] = role
    bot["instructions"] = instructions
    bot["createdAt"] = int(time.time() * 1000)
    bot["createdBy"] = main_id
    bot["sectionId"] = SECTION
    bot["workDir"] = FACTORY
    bot["permission"] = "workspace-write"
    bot["capabilities"] = []
    bot["packs"] = []
    for key in ("sessionId", "segments", "tasks", "modal", "avatarSlot"):
        bot.pop(key, None)
    if color:
        bot["color"] = color
    return bot

planner = fresh(
    planner_old,
    "谷粒·策划01",
    "策划",
    planner_old["instructions"]
    .replace("谷粒·执行01-MMX", "谷粒·执行01")
    .replace("谷粒·复审01-DS", "谷粒·复审01"),
    color="green",
)
executor = fresh(
    exec_old,
    "谷粒·执行01",
    "执行",
    "你是谷粒软件工厂的执行位。只按主脑派单改代码或写稿，交付物必须落在指定路径。"
    "回执只写文件路径、命令、退出码、sha256/字数等可核验证据，以及未做项；"
    "不编造事实、不自行验收、不越界改其他项目。",
    color="cyan",
)
reviewer = fresh(
    review_old,
    "谷粒·复审01",
    "复审",
    "你是谷粒软件工厂的复审位。只读复核，不改文件、不改写产物。"
    "只判三类：事实有无出处、是否有主观承诺或夸大、是否与事实源直接矛盾。"
    "结论只给 PASS 或 REJECT，附核验命令、哈希/文件路径和依据；证据不足按 REJECT。",
    color="red",
)

main = deepcopy(old[main_id])
for key in ("sessionId", "segments", "tasks", "modal"):
    main.pop(key, None)
main["sectionId"] = SECTION
main["workDir"] = FACTORY
main["permission"] = "workspace-write"

new_bots = {main["id"]: main, planner["id"]: planner, executor["id"]: executor, reviewer["id"]: reviewer}
state["bots"] = new_bots
state["mainBotIds"] = [main_id]
state["rooms"] = {}
state["agents"] = {}
state["works"] = {}
state["requests"] = {}
state["exchangeTurns"] = {}
state["questions"] = {}
state["views"] = {}
state["closedCards"] = {}
state["switching"] = {}
state["computer"] = {}
state["roomBatches"] = {}
state["abandonedWorks"] = {}
state["secretRequests"] = {}
state["privateArchives"] = []
state["exchanges"] = []
state["sessionModelSelections"] = {}
state["revision"] = int(state.get("revision", 0)) + 1
state.setdefault("localAgents", {})["sessions"] = {}
state["localAgents"]["custom"] = []
state["sections"] = [{"id": SECTION, "name": "公共岗位"}]
STATE.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

mcp = json.loads(MCP.read_text(encoding="utf-8"))
mcp["clients"] = [
    {
        "id": "bc173cad-1630-4fe4-ba2e-3150c6235ef0",
        "name": "谷粒代码接入",
        "hash": "2747babc43e2c65abd82db9c72b98ac58d8a5d0477348d2d1a1c39c98fc9ea45",
        "bots": [executor["id"], reviewer["id"]],
        "rooms": [],
        "createdAt": 1795622973049,
        "lastUsedAt": 0,
    }
]
MCP.write_text(json.dumps(mcp, ensure_ascii=False, indent=2), encoding="utf-8")

bots = json.loads(BOTS_JSON.read_text(encoding="utf-8"))
for slot in bots["slots"]:
    if slot["slot"] == "执行01":
        slot["bot_id"] = executor["id"]
    elif slot["slot"] == "复审01":
        slot["bot_id"] = reviewer["id"]
BOTS_JSON.write_text(json.dumps(bots, ensure_ascii=False, indent=2), encoding="utf-8")

manifest = {
    "createdAt": datetime.now().isoformat(timespec="seconds"),
    "main": {"name": main["name"], "id": main["id"]},
    "new": {
        "planner": {"name": planner["name"], "id": planner["id"]},
        "executor": {"name": executor["name"], "id": executor["id"]},
        "reviewer": {"name": reviewer["name"], "id": reviewer["id"]},
    },
    "removedBots": sorted(
        [{"name": b.get("name"), "id": b.get("id")} for b in old.values() if b.get("id") != main_id],
        key=lambda x: x["name"] or "",
    ),
    "removedRooms": ["session-2a98d924-0841-40a0-9c68-0c1c6668be95"],
}
Path(r"D:\guli\projects\guli-factory\docs\agents\dsh-clean-env-20261126.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
)

print(json.dumps(manifest, ensure_ascii=False, indent=2))
