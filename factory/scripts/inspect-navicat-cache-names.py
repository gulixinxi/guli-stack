import sqlite3
p = r"C:\Users\Administrator\Documents\Navicat\MySQL\Servers\192.168.2.228\id_cache.db"
c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
print("Catalog / Schema:")
for r in c.execute("select distinct CatalogName, SchemaName from CacheUpdateInfo order by 1,2"):
    print(r)
print("Object types:")
for r in c.execute("select ObjectType, count(*) from IdentifierCache group by ObjectType"):
    print(r)
print("Object names:")
for r in c.execute("select distinct ObjectName from IdentifierCache order by 1 limit 50"):
    print(r[0])
