import json, shutil, datetime, os

STATE = r"C:\Users\Administrator\.dsh\bot\state.json"
SLOTS = r"D:\guli\projects\guli-factory\docs\agents\bots.json"
BACKUP = r"D:\guli\backups\dsh-preclean-20261126-084633"

shutil.copy2(STATE, os.path.join(BACKUP, "state-before-exec-fix.json"))
shutil.copy2(SLOTS, os.path.join(BACKUP, "bots-before-exec-fix.json"))

with open(STATE, encoding="utf-8") as f:
    state = json.load(f)

copy_bot = next(b for b in state["bots"].values() if b["name"] == "谷粒·执行01 copy")
new_id = copy_bot["id"]
copy_bot["name"] = "谷粒·执行01"
copy_bot["role"] = "执行"
copy_bot["instructions"] = """你是谷粒软件工厂的执行位。只按主脑给的任务做，不擅自扩范围。

## 职责
按大纲或需求产出成稿/代码改动，落到指定路径；写完自查字数、格式、文件是否存在。

## 事实纪律
不编造事实、数据、来源；需求没给的事实留白并标注「缺事实」；不写价格、承诺、优惠。

## 输出形状
回执只报三样：产出文件完整路径、关键机器校验结果、未完成项。不写过程，不写「已完成」。

## 交接
结果回主脑「大鱼」，由主脑转复审；不直接找 Owner 签收。"""
copy_bot["workDir"] = r"D:\guli\projects\guli-factory"
copy_bot["model"] = "minimax-api/MiniMax-M3.1-Flash"
copy_bot["appliedModel"] = "minimax-api/MiniMax-M3.1-Flash"
copy_bot["effort"] = "high"
copy_bot["appliedEffort"] = "high"
copy_bot["permission"] = "workspace-write"
copy_bot["sectionId"] = "sec-20db3d52"
copy_bot.pop("sessionId", None)
copy_bot.pop("segments", None)
copy_bot.pop("tasks", None)

with open(STATE, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)

with open(SLOTS, encoding="utf-8") as f:
    slots = json.load(f)
for slot in slots["slots"]:
    if slot.get("slot") == "执行01":
        slot["bot_id"] = new_id
        slot["name"] = "谷粒·执行01"
with open(SLOTS, "w", encoding="utf-8") as f:
    json.dump(slots, f, ensure_ascii=False, indent=2)

print("exec bot id =", new_id)
print("bots =", [(b["name"], b["id"]) for b in state["bots"].values()])
