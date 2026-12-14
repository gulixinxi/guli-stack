import sqlite3, json
p = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
print("Per schema/type:")
for r in c.execute("select SchemaName, ObjectType, count(*) from IdentifierCache group by 1,2 order by 1,2"):
    print(r)
print("book_supply tables:")
for r in c.execute("select ObjectName from IdentifierCache where SchemaName='book_supply' and ObjectType='Table' order by 1"):
    print(r[0])
print("sample ObjectInfo:")
for r in c.execute("select ObjectName, ObjectInfo from IdentifierCache where SchemaName='book_supply' and ObjectType='Table' limit 2"):
    print(r[0], str(r[1])[:250])
