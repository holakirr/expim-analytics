from collections import defaultdict, deque
from datetime import date
from pathlib import Path
import sqlite3

ROOT = Path(__file__).parent
REPORT = (ROOT / 'report.sql').read_text(encoding='utf8')
FEES = ('commission', 'shipping', 'ads')


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def initialize(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='sale'").fetchone():
        scripts = [(ROOT / name).read_text(encoding='utf8') for name in ('schema.sql', 'demo.sql')]
        with db:
            db.executescript('BEGIN;\n' + '\n'.join(scripts))
            rebuild(db)


def rebuild(db):
    db.execute('DELETE FROM allocation')
    lots = defaultdict(deque)
    for r in db.execute('SELECT * FROM receipt ORDER BY day,id'):
        lots[r['product']].append(dict(r))
    for s in db.execute('''SELECT s.*,l.product,p.name FROM sale s
                            JOIN listing l ON s.listing=l.id JOIN product p ON p.id=l.product
                            ORDER BY s.day,s.id'''):
        queue = lots[s['product']]
        need = s['qty']
        while need:
            if not queue or queue[0]['day'] > s['day']:
                raise ValueError(f"{s['name']}, {s['day']}. Для продажи №{s['id']} не хватает {need} шт.")
            lot = queue[0]
            take = min(need, lot['qty'])
            db.execute('INSERT INTO allocation VALUES (?,?,?)', (s['id'], lot['id'], take))
            need -= take
            lot['qty'] -= take
            if not lot['qty']:
                queue.popleft()


def check_day(value):
    try:
        if date.fromisoformat(value).isoformat() == value and len(value) == 10:
            return value
    except (ValueError, TypeError):
        pass
    raise ValueError('Проверьте дату')


def add(db, data):
    if not isinstance(data, dict) or data.get('type') not in ('receipt', 'sale'):
        raise ValueError('Проверьте тип операции')
    sale = data['type'] == 'sale'
    day = check_day(data.get('day'))
    for key in ['product', 'qty', 'price'] + (list(FEES) if sale else []):
        n = data.get(key)
        low, high = (1, 100000) if key in ('product', 'qty') else (0, 100000000)
        if type(n) is not int or not low <= n <= high:
            raise ValueError('Проверьте количество, цену и расходы')
    with db:
        db.execute('BEGIN IMMEDIATE')
        product = data['product']
        if not db.execute('SELECT 1 FROM product WHERE id=?', (product,)).fetchone():
            raise ValueError('Выберите товар')
        args = (data['qty'], data['price'])
        if sale:
            link = db.execute('SELECT id FROM listing WHERE product=? AND market=?',
                              (product, str(data.get('market')))).fetchone()
            if not link:
                raise ValueError('Выберите площадку')
            sid = db.execute('INSERT INTO sale(day,listing,qty,price) VALUES (?,?,?,?)',
                             (day, link[0], *args)).lastrowid
            db.executemany('INSERT INTO expense VALUES (?,?,?)', [(sid, k, data[k]) for k in FEES])
        else:
            db.execute('INSERT INTO receipt(day,product,qty,price) VALUES (?,?,?,?)',
                       (day, product, *args))
        rebuild(db)


def report(db, start='', end=''):
    def rows(sql, *args):
        return [dict(r) for r in db.execute(sql, args)]

    with db:
        db.execute('BEGIN')
        first, last = db.execute('''SELECT min(day),max(day) FROM
                                     (SELECT day FROM sale UNION ALL SELECT day FROM receipt)''').fetchone()
        start, end = check_day(start or first), check_day(end or last)
        if start > end:
            raise ValueError('Начало периода позже окончания')
        sales = rows(REPORT, start, end)
        parts = defaultdict(list)
        for part in rows('''SELECT a.*,r.day,r.price FROM allocation a
                            JOIN receipt r ON r.id=a.receipt JOIN sale s ON s.id=a.sale
                            WHERE s.day BETWEEN ? AND ? ORDER BY r.day,r.id''', start, end):
            parts[part['sale']].append(part)
        for s in sales:
            s['lots'] = parts[s['id']]
        receipts = rows('''SELECT r.*,r.qty-coalesce(used.qty,0) AS balance FROM receipt r
                           LEFT JOIN (SELECT receipt,sum(a.qty) qty FROM allocation a
                                      JOIN sale s ON s.id=a.sale WHERE s.day<=? GROUP BY receipt) used
                           ON used.receipt=r.id WHERE r.day<=? ORDER BY r.day,r.id''', end, end)
        return dict(start=start, end=end, products=rows('SELECT * FROM product'),
                    sales=sales, receipts=receipts)
