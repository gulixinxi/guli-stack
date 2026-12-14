import json
from urllib.parse import urlparse, unquote
import pymysql

ENV = r'D:\guli\projects\book-wholesale\book-server\.env'
OUT = r'D:\guli\projects\guli-factory\docs\projects\LIBRETAIL\D3-SALES-DB-VERIFY.json'
TABLES = ['sales_order', 'sales_order_line', 'inventory_allocation', 'marc_record']

line = next(x for x in open(ENV, encoding='utf-8') if x.strip().startswith('DATABASE_URL='))
url = urlparse(line.split('=', 1)[1].strip().strip('"'))
conn = pymysql.connect(
    host=url.hostname, port=url.port, user=unquote(url.username),
    password=unquote(url.password), database='book_supply', charset='utf8mb4'
)
cur = conn.cursor(pymysql.cursors.DictCursor)

result = {'table': {}, 'indexes': {}, 'rows': {}, 'totals': {}, 'migrations': []}

cur.execute("""
    SELECT COUNT(*) AS total FROM information_schema.TABLES
    WHERE TABLE_SCHEMA='book_supply' AND TABLE_NAME <> '_prisma_migrations'
""")
result['business_table_count'] = cur.fetchone()['total']

cur.execute("""
    SELECT COUNT(*) AS total FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA='book_supply' AND TABLE_NAME <> '_prisma_migrations'
""")
result['business_column_count'] = cur.fetchone()['total']

cur.execute("""
    SELECT COUNT(*) AS total FROM information_schema.TABLE_CONSTRAINTS
    WHERE TABLE_SCHEMA='book_supply' AND CONSTRAINT_TYPE='FOREIGN KEY'
""")
result['foreign_key_count'] = cur.fetchone()['total']

for t in TABLES:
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

cur.execute("SELECT status, COUNT(*) AS total FROM marc_record GROUP BY status ORDER BY status")
result['marc_status'] = cur.fetchall()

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
    SELECT migration_name, applied_steps_count, rolled_back_at
    FROM _prisma_migrations ORDER BY started_at
""")
result['migrations'] = [
    {k: (str(v) if k == 'rolled_back_at' else v) for k, v in row.items()}
    for row in cur.fetchall()
]

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
    f.write('\n')

print(json.dumps({
    'tables': result['business_table_count'],
    'columns': result['business_column_count'],
    'foreign_keys': result['foreign_key_count'],
    'rows': result['rows'],
    'marc_status': result['marc_status'],
    'totals': result['totals'],
    'migrations': len(result['migrations']),
}, ensure_ascii=False, indent=2))
conn.close()
