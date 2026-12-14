import json
import shutil
from datetime import datetime
from pathlib import Path

STATE = Path(r"C:\Users\Administrator\.dsh\bot\state.json")

data = json.loads(STATE.read_text(encoding="utf-8"))
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
backup = Path(rf"D:\guli\backups\ds-bot-state-20261126-before-rename-{stamp}.json")
backup.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(STATE, backup)

RENAMES = {
    "session-44ba8e11-2d36-456b-9813-466b856ecf04": ("谷粒·执行01", "执行"),
    "session-1d0c6730-1f6e-4580-ae6a-8a9c68c5ba18": ("谷粒·复审01", "复审"),
}

for bot_id, (name, role) in RENAMES.items():
    bot = data["bots"][bot_id]
    bot["name"] = name
    bot["role"] = role

for bot in data["bots"].values():
    if bot.get("instructions"):
        bot["instructions"] = (
            bot["instructions"]
            .replace("谷粒·执行01-MMX", "谷粒·执行01")
            .replace("谷粒·复审01-DS", "谷粒·复审01")
        )

tmp = STATE.with_suffix(".json.tmp")
tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
tmp.replace(STATE)

print(f"backup={backup}")
for bot in data["bots"].values():
    print(f"{bot['name']} | {bot['id']} | {bot.get('role','')}")
