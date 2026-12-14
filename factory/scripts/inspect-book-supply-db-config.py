from urllib.parse import urlparse, unquote
import pymysql

p = r"D:\guli\projects\book-wholesale\book-server\.env"
line = [x for x in open(p, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username), password=unquote(u.password), database="book_supply", charset="utf8mb4")
cur = c.cursor()
cur.execute("SELECT @@character_set_database, @@collation_database, @@default_storage_engine, @@time_zone, @@sql_mode")
print("SERVER", cur.fetchone())
cur.execute("SELECT table_name, engine, table_collation FROM information_schema.tables WHERE table_schema='book_supply' ORDER BY table_name")
for r in cur.fetchall():
    print(r)
c.close()
