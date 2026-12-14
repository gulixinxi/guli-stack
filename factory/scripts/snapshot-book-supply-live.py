import json, hashlib, re
from urllib.parse import urlparse, unquote
import pymysql

ENV = r"D:\guli\projects\book-wholesale\book-server\.env"
OUT = r"D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\BOOK-SUPPLY-LIVE-SNAPSHOT.json"
DB = "book_supply"

u = None
for line in open(ENV, encoding="utf-8"):
    if line.strip().startswith("DATABASE_URL="):
        u = urlparse(line.split("=", 1)[1].strip().strip('"').strip("'"))
        break
conn = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username or ""), password=unquote(u.password or ""), database=DB, charset="utf8mb4", connect_timeout=5)
with conn.cursor() as cur:
    cur.execute("SET SESSION TRANSACTION READ ONLY")
    cur.execute("SELECT VERSION(), @@hostname, @@port, DATABASE(), CURRENT_USER()")
    server = cur.fetchone()
    cur.execute("""SELECT table_name, column_name, ordinal_position, data_type, column_type, is_nullable, column_default, extra, character_maximum_length, numeric_precision, numeric_scale
                   FROM information_schema.columns WHERE table_schema=%s ORDER BY table_name, ordinal_position""", (DB,))
    columns = [dict(zip(["table","column","ordinal","data_type","column_type","nullable","default","extra","char_len","num_precision","num_scale"], r)) for r in cur.fetchall()]
    cur.execute("""SELECT table_name, index_name, non_unique, seq_in_index, column_name, index_type
                   FROM information_schema.statistics WHERE table_schema=%s ORDER BY table_name, index_name, seq_in_index""", (DB,))
    indexes = [dict(zip(["table","index","non_unique","seq","column","type"], r)) for r in cur.fetchall()]
    cur.execute("""SELECT constraint_name, table_name, column_name, referenced_table_name, referenced_column_name
                   FROM information_schema.key_column_usage
                   WHERE table_schema=%s AND referenced_table_name IS NOT NULL
                   ORDER BY table_name, constraint_name, ordinal_position""", (DB,))
    fks = [dict(zip(["constraint","table","column","ref_table","ref_column"], r)) for r in cur.fetchall()]
    cur.execute("SHOW TABLES")
    tables = [r[0] for r in cur.fetchall()]

payload = {
    "record_id": "BOOK-SUPPLY-LIVE-SNAPSHOT-20261127",
    "generated_at": "2026-11-27T07:16:00+08:00",
    "server": {"version": server[0], "hostname": server[1], "internal_port": server[2], "database": server[3], "current_user": server[4]},
    "table_count": len(tables),
    "column_count": len(columns),
    "index_entry_count": len(indexes),
    "foreign_key_count": len(fks),
    "tables": tables,
    "columns": columns,
    "indexes": indexes,
    "foreign_keys": fks,
}
raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
payload["sha256"] = hashlib.sha256(raw).hexdigest().upper()
open(OUT, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
print("SERVER", server)
print("TABLES/COLUMNS/INDEX_ENTRIES/FKS", len(tables), len(columns), len(indexes), len(fks))
print("SNAPSHOT", OUT)
print("SHA256", payload["sha256"])
conn.close()
