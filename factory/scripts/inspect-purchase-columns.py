from urllib.parse import urlparse, unquote
import pymysql

p = r"D:\guli\projects\book-wholesale\book-server\.env"
line = [x for x in open(p, encoding="utf-8") if x.strip().startswith("DATABASE_URL=")][0]
u = urlparse(line.split("=", 1)[1].strip().strip('"'))
c = pymysql.connect(host=u.hostname, port=u.port, user=unquote(u.username), password=unquote(u.password), database="book_supply")
cur = c.cursor()
cur.execute("""
SELECT table_name, column_name, column_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema='book_supply'
  AND table_name IN ('purchase_order','purchase_order_item','purchase_receipt','purchase_receipt_item')
ORDER BY table_name, ordinal_position
""")
for r in cur.fetchall():
    print(r)
c.close()
