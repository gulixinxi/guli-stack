from urllib.parse import urlparse, unquote
from datetime import datetime, timezone, timedelta
import json
import pymysql

ENV = r"D:\guli\projects\book-wholesale\book-server\.env"
OUT = r"D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\D2-DB-VERIFY.json"

line = [x for x in open(ENV, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(
    host=u.hostname,
    port=u.port,
    user=unquote(u.username),
    password=unquote(u.password),
    database="book_supply",
    cursorclass=pymysql.cursors.DictCursor,
)
cur = c.cursor()

cur.execute("""
SELECT column_name, column_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema='book_supply' AND table_name='purchase_order'
  AND column_name IN ('order_type','batch_no')
ORDER BY column_name
""")
columns = cur.fetchall()

cur.execute("""
SELECT index_name, non_unique, seq_in_index, column_name
FROM information_schema.statistics
WHERE table_schema='book_supply' AND table_name='purchase_order'
  AND index_name='idx_purchase_order_batch_no'
ORDER BY seq_in_index
""")
index = cur.fetchall()

cur.execute("""
SELECT column_name, column_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema='book_supply' AND table_name='library_batch'
ORDER BY ordinal_position
""")
batch_columns = cur.fetchall()

cur.execute("""
SELECT index_name, non_unique, seq_in_index, column_name
FROM information_schema.statistics
WHERE table_schema='book_supply' AND table_name='library_batch'
ORDER BY index_name, seq_in_index
""")
batch_indexes = cur.fetchall()

cur.execute("""
SELECT COUNT(*) AS total,
       SUM(order_type='LIBRARY') AS library_rows,
       SUM(order_type='RETAIL') AS retail_rows,
       SUM(batch_no IS NULL) AS null_batch_rows
FROM purchase_order
""")
rows = cur.fetchone()

cur.execute("SELECT COUNT(*) AS total FROM library_batch")
batch_rows = cur.fetchone()

cur.execute("""
SELECT COUNT(*) AS total_rows
FROM information_schema.tables
WHERE table_schema='book_supply' AND table_type='BASE TABLE'
  AND table_name <> '_prisma_migrations'
""")
business_table_count = cur.fetchone()["total_rows"]

cur.execute("""
SELECT COUNT(*) AS total_rows
FROM information_schema.tables
WHERE table_schema='book_supply' AND table_type='BASE TABLE'
""")
total_table_count = cur.fetchone()["total_rows"]

cur.execute("""
SELECT COUNT(*) AS total_rows
FROM information_schema.columns
WHERE table_schema='book_supply' AND table_name <> '_prisma_migrations'
""")
business_column_count = cur.fetchone()["total_rows"]

cur.execute("""
SELECT COUNT(*) AS total_rows
FROM information_schema.columns
WHERE table_schema='book_supply'
""")
total_column_count = cur.fetchone()["total_rows"]

cur.execute("""
SELECT COUNT(*) AS total_rows
FROM information_schema.referential_constraints
WHERE constraint_schema='book_supply'
""")
fk_count = cur.fetchone()["total_rows"]

cur.execute("""
SELECT migration_name, checksum, finished_at, applied_steps_count, rolled_back_at
FROM _prisma_migrations
ORDER BY started_at
""")
migrations = cur.fetchall()
for m in migrations:
    if m["finished_at"] is not None:
        m["finished_at"] = m["finished_at"].isoformat()
    if m["rolled_back_at"] is not None:
        m["rolled_back_at"] = m["rolled_back_at"].isoformat()

payload = {
    "record_id": "BOOK-WHOLESALE-D2-20261127",
    "checked_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
    "database": "book_supply",
    "columns": columns,
    "index": index,
    "library_batch_columns": batch_columns,
    "library_batch_indexes": batch_indexes,
    "purchase_order_rows": rows,
    "library_batch_rows": batch_rows,
    "business_table_count": business_table_count,
    "business_column_count": business_column_count,
    "total_table_count": total_table_count,
    "total_column_count": total_column_count,
    "foreign_key_count": fk_count,
    "migrations": migrations,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(json.dumps(payload, ensure_ascii=False, indent=2))
c.close()
