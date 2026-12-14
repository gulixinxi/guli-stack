import sqlite3
p = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
for r in c.execute("select * from CacheUpdateInfo where SchemaName='book_supply'"):
    print(r)
