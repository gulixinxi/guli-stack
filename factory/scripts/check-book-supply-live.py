import os, re, sys
from urllib.parse import urlparse, unquote
import pymysql

ENV = r"D:\guli\projects\book-wholesale\book-server\.env"
SCHEMA = r"D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma"

def load_url(path):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("DATABASE_URL="):
            raw = line.split("=", 1)[1].strip().strip('"').strip("'")
            return urlparse(raw)
    raise RuntimeError("DATABASE_URL missing")

u = load_url(ENV)
if u.scheme != "mysql":
    raise RuntimeError("not mysql")
conn = pymysql.connect(
    host=u.hostname, port=u.port or 3306, user=unquote(u.username or ""),
    password=unquote(u.password or ""), database=(u.path or "").lstrip("/"),
    charset="utf8mb4", connect_timeout=5, read_timeout=15, write_timeout=15,
)
with conn.cursor() as cur:
    cur.execute("SET SESSION TRANSACTION READ ONLY")
    cur.execute("SELECT VERSION(), @@hostname, @@port, DATABASE(), CURRENT_USER()")
    print("SERVER", cur.fetchone())
    cur.execute("SHOW TABLES")
    tables = [r[0] for r in cur.fetchall()]
    print("TABLE_COUNT", len(tables))
    print("TABLES", ",".join(tables))
    cur.execute("SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=%s", (u.path.lstrip("/"),))
    print("COLUMN_COUNT", cur.fetchone()[0])
    cur.execute("SELECT COUNT(DISTINCT index_name) FROM information_schema.statistics WHERE table_schema=%s", (u.path.lstrip("/"),))
    print("INDEX_COUNT", cur.fetchone()[0])
    cur.execute("SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=%s AND constraint_type='FOREIGN KEY'", (u.path.lstrip("/"),))
    print("FK_COUNT", cur.fetchone()[0])

models = []
text = open(SCHEMA, encoding="utf-8").read()
for m in re.finditer(r"^model\s+(\w+)\s*\{([\s\S]*?)^\}", text, re.M):
    body = m.group(2)
    mm = re.search(r'@@map\("([^"]+)"\)', body)
    models.append(mm.group(1) if mm else m.group(1))
print("PRISMA_TABLES", len(models))
print("MISSING_IN_DB", sorted(set(models) - set(tables)))
print("EXTRA_IN_DB", sorted(set(tables) - set(models)))
conn.close()
