import json
p = r"D:\guli\backups\ds-bot-state-20261126-before-rename-20261126-042738.json"
s = json.load(open(p, encoding="utf-8"))
for b in s["bots"].values():
    if b.get("role") == "执行":
        print("---", b.get("name"), "instrlen", len(b.get("instructions") or ""))
        print((b.get("instructions") or "")[:3000])
