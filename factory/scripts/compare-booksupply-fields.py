import re, sqlite3
schema_path = r"D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma"
cache_path = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
text = open(schema_path, encoding="utf-8").read()
model_blocks = {}
for m in re.finditer(r"^model\s+(\w+)\s*\{([\s\S]*?)^\}", text, re.M):
    model_blocks[m.group(1)] = m.group(2)
models = set(model_blocks)
expected = {}
for name, body in model_blocks.items():
    mm = re.search(r'@@map\("([^"]+)"\)', body)
    table = mm.group(1) if mm else name
    cols = set()
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith('//') or line.startswith('@@'):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        fname, ftype = parts[0], parts[1]
        base_type = ftype.rstrip('?')
        if base_type in models or ftype.endswith('[]'):
            continue
        cm = re.search(r'@map\("([^"]+)"\)', line)
        cols.add(cm.group(1) if cm else fname)
    expected[table] = cols
c = sqlite3.connect(f"file:{cache_path}?mode=ro", uri=True)
actual = {}
for tbl, col in c.execute("select ObjectHolderName, ObjectName from IdentifierCache where SchemaName='book_supply' and ObjectType='Field'"):
    actual.setdefault(tbl, set()).add(col)
print("expected_tables", len(expected), "actual_tables", len(actual))
print("expected_fields", sum(map(len, expected.values())), "actual_fields", sum(map(len, actual.values())))
missing_tables = sorted(set(expected) - set(actual))
extra_tables = sorted(set(actual) - set(expected))
print("missing_tables", missing_tables)
print("extra_tables", extra_tables)
missing_cols = []
extra_cols = []
for t in sorted(set(expected) & set(actual)):
    for col in sorted(expected[t] - actual[t]):
        missing_cols.append(f"{t}.{col}")
    for col in sorted(actual[t] - expected[t]):
        extra_cols.append(f"{t}.{col}")
print("missing_cols_count", len(missing_cols))
print("missing_cols", missing_cols[:30])
print("extra_cols_count", len(extra_cols))
print("extra_cols", extra_cols[:30])
