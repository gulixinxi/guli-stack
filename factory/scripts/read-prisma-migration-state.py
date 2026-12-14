from datetime import datetime
from urllib.parse import urlparse, unquote
import json
import pymysql

p = r"D:\guli\projects\book-wholesale\book-server\.env"
line = [x for x in open(p, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username), password=unquote(u.password), database="book_supply")
cur = c.cursor()
cur.execute("SELECT migration_name, checksum, finished_at, applied_steps_count, rolled_back_at FROM _prisma_migrations ORDER BY started_at")
rows = []
for r in cur.fetchall():
    rows.append({
        "migration_name": r[0],
        "checksum": r[1],
        "finished_at": r[2].isoformat() if isinstance(r[2], datetime) else (str(r[2]) if r[2] else None),
        "applied_steps_count": r[3],
        "rolled_back_at": r[4].isoformat() if isinstance(r[4], datetime) else (str(r[4]) if r[4] else None),
    })
out = {
    "record_id": "PRISMA-MIGRATION-STATE-20261127",
    "generated_at": "2026-11-27T08:20:00+08:00",
    "database": "book_supply",
    "migration_count": len(rows),
    "migrations": rows,
}
path = r"D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\PRISMA-MIGRATION-STATE.json"
open(path, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(out, ensure_ascii=False, indent=2))
c.close()
