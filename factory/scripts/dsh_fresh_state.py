import json, os, shutil

path = r"C:\Users\Administrator\.dsh\bot\state.json"
mcp_path = r"C:\Users\Administrator\.dsh\bot\mcp.json"

with open(path, encoding="utf-8") as f:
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

with open(path, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)

with open(mcp_path, encoding="utf-8") as f:
    mcp = json.load(f)
mcp["clients"] = []
with open(mcp_path, "w", encoding="utf-8") as f:
    json.dump(mcp, f, ensure_ascii=False, indent=2)

print("state cleaned; bots=", len(state.get("bots", {})), "rooms=", len(state.get("rooms", {})))
print("mcp clients=", len(mcp.get("clients", [])))
