import sqlite3, sys
p = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
tables = [r[0] for r in c.execute("select name from sqlite_master where type='table' order by name")]
print("TABLES", tables)
for t in tables:
    cols = [r[1] for r in c.execute(f"pragma table_info({t})")]
    print(t, cols)
