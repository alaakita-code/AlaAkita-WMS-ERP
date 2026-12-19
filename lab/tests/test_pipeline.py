import itertools
import tempfile
import unittest
from pathlib import Path
from pipeline import classify,read_csv,run,validate
ROOT=Path(__file__).resolve().parents[1]
H=read_csv(ROOT/'data/history.csv')
C=read_csv(ROOT/'data/current.csv')
class PipelineTests(unittest.TestCase):
    def test_oracle(self):
        r=classify(C,H)
        self.assertEqual(r['counts'],{'READY':3,'HISTORY_DUPLICATE':1,'BATCH_DUPLICATE':1,'INVALID':0,'CONFLICT':0})
        self.assertEqual([x[0] for x in r['queue']],['TX-003','TX-004','TX-005'])
        self.assertEqual(sum(int(x[-1]) for x in r['queue']),19)
    def test_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'mock.db'
            self.assertEqual(run(db,C,H,True)['ledger_count'],5)
            r=run(db,C,commit=True)
            self.assertEqual((r['posted'],r['ledger_count'],r['status']),(0,5,'EMPTY'))
    def test_hold(self):
        with tempfile.TemporaryDirectory() as d:
            r=run(Path(d)/'mock.db',read_csv(ROOT/'data/conflict.csv'),H,True)
            self.assertEqual((r['status'],r['posted'],r['ledger_count']),('HOLD',0,2))
    def test_conflict_in_batch(self):
        r=classify([C[1],(*C[1][:-1],'7')],H)
        self.assertEqual((r['status'],r['counts']['CONFLICT']),('HOLD',1))
    def test_history_duplicate(self):
        with self.assertRaises(ValueError): classify(C,H+H)
    def test_property_permutations(self):
        for p in itertools.permutations(C):
            self.assertEqual(classify(p,H)['queue'],classify(C,H)['queue'])
    def test_validation(self):
        r=C[1]
        for q in ('0','01','1000000','-3','1.0',''):
            self.assertFalse(validate((*r[:-1],q)))
        self.assertFalse(validate((r[0],'2026-02-29',*r[2:])))
        self.assertTrue(validate((r[0],'2024-02-29',*r[2:])))
        self.assertFalse(validate(('=CMD()',*r[1:])))
    def test_empty(self): self.assertEqual(classify([],H)['status'],'EMPTY')
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'mock.db'
            run(db,[],H)
            with self.assertRaises(ValueError): run(db,C,H,True)
            self.assertEqual(run(db,[])['ledger_count'],2)
if __name__=='__main__': unittest.main()
