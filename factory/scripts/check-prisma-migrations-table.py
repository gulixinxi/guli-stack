from urllib.parse import urlparse, unquote
import pymysql

p = r"D:\guli\projects\book-wholesale\book-server\.env"
line = [x for x in open(p, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username), password=unquote(u.password), database="book_supply")
cur = c.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='book_supply' AND table_name='_prisma_migrations'")
rows = cur.fetchall()
print("HAS_MIGRATIONS_TABLE", len(rows), rows)
if rows:
    cur.execute("SELECT migration_name, finished_at, applied_steps_count FROM _prisma_migrations")
    print("MIGRATIONS", cur.fetchall())
c.close()
