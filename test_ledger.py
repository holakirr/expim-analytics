import unittest
import ledger


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.db = ledger.connect(':memory:')
        self.addCleanup(self.db.close)
        ledger.initialize(self.db)

    def test_fifo_and_finances(self):
        data = ledger.report(self.db)
        sales = data['sales']
        self.assertEqual([(x['receipt'], x['qty']) for x in sales[0]['lots']], [(1, 1), (2, 1)])
        self.assertEqual([s['profit'] for s in sales], [65000, 20000, 76000])
        self.assertEqual([sum(s[k] for s in sales) for k in ('revenue', 'cost', 'fees', 'profit')],
                         [690000, 400000, 129000, 161000])
        self.assertEqual(sum(r['balance'] * r['price'] for r in data['receipts']), 280000)

    def test_backdated_receipt_and_period(self):
        ledger.add(self.db, dict(type='receipt', day='2026-12-02', product=1, qty=2, price=50001))
        data = ledger.report(self.db, '2026-12-06', '2026-12-06')
        self.assertEqual([s['cost'] for s in data['sales']], [50001])
        self.assertEqual([r['balance'] for r in data['receipts']], [0, 0, 3, 5])

    def test_sale_and_atomic_rollback_on_later_shortage(self):
        sale = dict(type='sale', day='2026-12-08', product=1, market='WB',
                    qty=1, price=130000, commission=5000, shipping=0, ads=0)
        ledger.add(self.db, sale)
        before = ledger.report(self.db)
        self.assertEqual(before['sales'][-1]['profit'], 25000)
        with self.assertRaisesRegex(ValueError, '2026-12-08'):
            ledger.add(self.db, dict(sale, day='2026-12-04'))
        self.assertEqual(ledger.report(self.db), before)
