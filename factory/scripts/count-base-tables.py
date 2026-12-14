from urllib.parse import urlparse, unquote
import pymysql

p = r"D:\guli\projects\book-wholesale\book-server\.env"
line = [x for x in open(p, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username), password=unquote(u.password), database="book_supply")
cur = c.cursor()
for t in ["supplier", "sys_user", "book", "purchase_order", "purchase_receipt"]:
    cur.execute(f"SELECT COUNT(*) FROM {t}")
    print(t, cur.fetchone()[0])
c.close()
