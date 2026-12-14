"""把新建的「谷粒-GEO运営」群登记到 MCP 客户端可见列表与项目注册表。

只做两件事，都带备份：
1) ~/.dsh/bot/mcp.json：在 clients[0].rooms 里追加新群 id（MCP 的 list_groups/send_to_group 只认这里）。
2) ~/.dsh/bot/guli-projects.json：登记 projectId=GULI-GEO，roomId=新群，status=active。
"""

import io
import json
import shutil
import time

ROOM = "session-18a32d55-594b-48e1-a7c8-a05579198982"
ROOM2 = "session-fb33d340-fede-44ec-887e-b0d276f1721c"
LIZHANG = "session-ef28b2c7-3ba2-41ff-811c-af7d731cb354"
GPT = "session-dc40a8a2-f41f-4049-aa92-2c9b5d1d894a"
BOT = r"C:\Users\Administrator\.dsh\bot"
STAMP = time.strftime("%Y%m%d-%H%M%S")


def load(name):
    return json.load(io.open(f"{BOT}\\{name}", encoding="utf-8"))


def save(name, data):
    src = f"{BOT}\\{name}"
    shutil.copy2(src, f"{src}.bak-geogroup-{STAMP}")
    with io.open(src, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


mcp = load("mcp.json")
client = mcp["clients"][0]
added = []
for room in (ROOM,):
    if room not in client["rooms"]:
        client["rooms"].append(room)
        added.append(room)
save("mcp.json", mcp)

proj = load("guli-projects.json")
ids = [p.get("projectId") for p in proj["projects"]]
if "GULI-GEO" not in ids:
    proj["projects"].append({
        "roomId": ROOM,
        "projectId": "GULI-GEO",
        "name": "谷粒GEO运营",
        "short": "GEO运营",
        "owner": "Owner",
        "status": "active",
        "weightPolicy": "standard",
        "evidenceRoot": r"D:\guli\projects\guli-factory",
        "botAllowlist": [LIZHANG, GPT],
        "activatedBy": "Owner",
        "activatedAt": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "tone": "geo",
    })
    proj["updatedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    save("guli-projects.json", proj)
    print("[OK] 项目注册表已登记 GULI-GEO")
else:
    print("[SKIP] 项目注册表已有 GULI-GEO")

print("[OK] mcp.json rooms 追加:", added or "无变化")
print("     当前 rooms:", client["rooms"])