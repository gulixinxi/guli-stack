import json
from urllib.parse import urlparse, unquote
import pymysql

ENV = r'D:\guli\projects\book-wholesale\book-server\.env'
OUT = r'D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\INVENTORY-DB-VERIFY.json'

line = next(x for x in open(ENV, encoding='utf-8') if x.strip().startswith('DATABASE_URL='))
url = urlparse(line.split('=', 1)[1].strip().strip('"'))
conn = pymysql.connect(
    host=url.hostname, port=url.port, user=unquote(url.username),
    password=unquote(url.password), database='book_supply', charset='utf8mb4'
)
cur = conn.cursor(pymysql.cursors.DictCursor)

tables = ['organization', 'inventory_pool', 'stock_movement']
result = {'table': {}, 'indexes': {}, 'rows': {}, 'organizations': [], 'totals': {}, 'migrations': []}

for t in tables:
    cur.execute("""
        SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA='book_supply' AND TABLE_NAME=%s
        ORDER BY ORDINAL_POSITION
    """, (t,))
    result['table'][t] = cur.fetchall()
    cur.execute("""
        SELECT INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA='book_supply' AND TABLE_NAME=%s
        ORDER BY INDEX_NAME, SEQ_IN_INDEX
    """, (t,))
    result['indexes'][t] = cur.fetchall()
    cur.execute(f'SELECT COUNT(*) AS total FROM `{t}`')
    result['rows'][t] = cur.fetchone()['total']

cur.execute('SELECT id, code, name, channel, status FROM organization ORDER BY id')
result['organizations'] = [{k: (str(v) if k == 'id' else v) for k, v in row.items()} for row in cur.fetchall()]

cur.execute('SELECT COALESCE(SUM(stock_qty), 0) AS total FROM book WHERE deleted_at IS NULL')
book_total = int(cur.fetchone()['total'])
cur.execute('SELECT COALESCE(SUM(balance_qty), 0) AS total FROM inventory_pool')
pool_total = int(cur.fetchone()['total'])
cur.execute('SELECT COALESCE(SUM(qty_delta), 0) AS total FROM stock_movement')
movement_total = int(cur.fetchone()['total'])
result['totals'] = {
    'book_stock_total': book_total,
    'pool_balance_total': pool_total,
    'movement_qty_total': movement_total,
    'pool_minus_book': pool_total - book_total,
    'movement_minus_pool': movement_total - pool_total,
}

cur.execute("""
    SELECT migration_name, finished_at, applied_steps_count, rolled_back_at
    FROM _prisma_migrations
    ORDER BY started_at
""")
result['migrations'] = [{k: (str(v) if k in ('finished_at', 'rolled_back_at') else v) for k, v in row.items()} for row in cur.fetchall()]

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
    f.write('\n')

print(json.dumps({
    'rows': result['rows'],
    'totals': result['totals'],
    'migrations': len(result['migrations']),
}, ensure_ascii=False, indent=2))
conn.close()
