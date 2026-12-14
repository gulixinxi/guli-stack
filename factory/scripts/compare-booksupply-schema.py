import re, sqlite3, json
schema_path = r"D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma"
cache_path = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
text = open(schema_path, encoding="utf-8").read()
models = []
for m in re.finditer(r"^model\s+(\w+)\s*\{([\s\S]*?)^\}", text, re.M):
    name, body = m.group(1), m.group(2)
    mm = re.search(r'@@map\("([^"]+)"\)', body)
    models.append({"model": name, "table": mm.group(1) if mm else name})
c = sqlite3.connect(f"file:{cache_path}?mode=ro", uri=True)
tables = [r[0] for r in c.execute("select ObjectName from IdentifierCache where SchemaName='book_supply' and ObjectType='Table' order by 1")]
model_tables = sorted(x["table"] for x in models)
print("model_count", len(models))
print("cache_table_count", len(tables))
print("missing_in_cache", sorted(set(model_tables) - set(tables)))
print("extra_in_cache", sorted(set(tables) - set(model_tables)))
print("mapped")
for x in sorted(models, key=lambda y: y["table"]):
    print(x["table"], "<-", x["model"])
