import io
import json
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else r"sites\guliinfo\index.html"
h = io.open(path, encoding="utf-8").read()

blocks = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", h, re.S)
print("ld+json blocks:", len(blocks))
for b in blocks:
    d = json.loads(b)
    t = d.get("@type")
    print("  @type =", t, "| keys =", [k for k in d if k != "@context"][:6])

print("FAQ 条目:", h.count("<details"))
print("title:", re.search(r"<title>(.*?)</title>", h, re.S).group(1))
h1 = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
print("h1:", re.sub(r"<[^>]+>", "", h1.group(1)).strip() if h1 else "(none)")
print("h2 数:", len(re.findall(r"<h2", h)))
print("外链资源:", len(re.findall(r'(?:src|href)="https?://(?!guliinfo\.com)', h)))