"""Tests for preserving guards between independent committed rows."""
import contextlib, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import workflow as w
ROOT=Path(__file__).resolve().parents[1]
class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/'mock.db';w.init(self.db,ROOT/'data/history.csv')
        self.b=w.prepare(self.db,ROOT/'data/current.csv');w.approve(self.db,self.b['id'],self.b['approval_sha256'])
    def run_with_change(self,change,**kwargs):
        orig=w.row_transaction;calls=0
        @contextlib.contextmanager
        def hook(c):
            nonlocal calls
            with orig(c):yield
            calls+=1
            if calls==1:change()
        with patch.object(w,'row_transaction',hook):
            return w.execute(self.db,self.b['id'],**kwargs)
    def mutate(self,sql,args=()):
        with w.tx(self.db) as c:c.execute(sql,args)
    def test_unchanged_snapshot_revalidated_once(self):
        with patch.object(w,'classify',wraps=w.classify) as c:
            result=w.execute(self.db,self.b['id'])
            self.assertEqual(result['status'],'COMPLETED')
            self.assertEqual(c.call_count,1)
    def test_external_conflict_between_rows(self):
        r=self.run_with_change(lambda:self.mutate("INSERT INTO ledger VALUES('TX-004','2026-12-02','TPE-002','SFP-10G','OUT','9')"))
        self.assertEqual((r['status'],r['posted']),('HOLD',1))
    def test_deleted_history_between_rows(self):
        r=self.run_with_change(lambda:self.mutate("DELETE FROM ledger WHERE transaction_id='TX-001'"))
        self.assertEqual((r['status'],r['posted']),('HOLD',1))
    def test_source_tamper_between_rows(self):
        r=self.run_with_change(lambda:self.mutate("UPDATE batches SET raw=? WHERE id=?",(b'bad',self.b['id'])))
        self.assertEqual((r['status'],r['posted']),('HOLD',1))
    def test_checkpoint_deleted_ledger_between_rows(self):
        r=self.run_with_change(lambda:self.mutate("DELETE FROM ledger WHERE transaction_id='TX-003'"))
        self.assertEqual((r['status'],r['posted']),('HOLD',1))
    def test_stop_between_rows(self):
        r=self.run_with_change(lambda:w.control(self.db,False))
        self.assertEqual((r['status'],r['posted']),('PAUSED',1))
        w.control(self.db,True);self.assertEqual(w.execute(self.db,self.b['id'])['posted'],3)
    def test_identical_external_row_between_rows(self):
        r=self.run_with_change(lambda:self.mutate('INSERT INTO ledger VALUES(?,?,?,?,?,?)',self.b['queue'][1]))
        self.assertEqual((r['status'],r['posted']),('COMPLETED',2))
        self.assertEqual(r['checkpoints'][1]['result'],'ALREADY_PRESENT')
    def test_trigger_forces_fresh_validation(self):
        self.mutate("CREATE TRIGGER inject AFTER INSERT ON ledger WHEN NEW.transaction_id='TX-003' BEGIN UPDATE ledger SET quantity='0' WHERE transaction_id='TX-001'; END")
        r=w.execute(self.db,self.b['id'])
        self.assertEqual((r['status'],r['posted']),('HOLD',1))
    def test_atomic_checkpoint_failure_rolls_back(self):
        orig=w.audit
        def fail(c,b,event,**details):
            if event=='CHECKPOINT':raise sqlite3.OperationalError('injected audit failure')
            return orig(c,b,event,**details)
        with patch.object(w,'audit',fail):
            with self.assertRaises(sqlite3.OperationalError):w.execute(self.db,self.b['id'])
        self.assertEqual(w.status(self.db)['ledger_count'],2)
        self.assertEqual(w.execute(self.db,self.b['id'])['posted'],3)
    def test_strict_resume_gate_between_rows(self):
        with self.assertRaises(ValueError):
            self.run_with_change(lambda:self.mutate("UPDATE batches SET status='PAUSED' WHERE id=?",(self.b['id'],)),allow_paused=False)
        self.assertEqual(w.status(self.db)['ledger_count'],3)
    def test_data_version_probe(self):
        with contextlib.closing(sqlite3.connect(self.db)) as c:
            before=c.execute('PRAGMA data_version').fetchone()[0]
            c.execute("UPDATE settings SET value='1' WHERE key='enabled'");c.commit()
            self.assertEqual(before,c.execute('PRAGMA data_version').fetchone()[0])
            w.control(self.db,False)
            self.assertNotEqual(before,c.execute('PRAGMA data_version').fetchone()[0])
if __name__=='__main__':unittest.main()
