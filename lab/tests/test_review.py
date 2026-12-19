import tempfile,unittest
from pathlib import Path
import workflow as w,review as r
ROOT=Path(__file__).resolve().parents[1]
class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/'mock.db';w.init(self.db,ROOT/'data/history.csv')
        self.b=w.prepare(self.db,ROOT/'data/current.csv')
    def decide(self,a,b=None,digest=None,reason='synthetic review'):
        b=b or self.b;return r.decide(self.db,b['id'],digest or b['approval_sha256'],a,'SIM_TEST',reason)
    def test_queue_read_no_writes(self):
        q=r.queue(self.db);self.assertEqual(q['items'][0]['action'],'REVIEW')
        self.assertEqual(w.status(self.db)['ledger_count'],2)
        with self.assertRaises(ValueError):r.run(self.db,self.b['id'])
    def test_approve_explicit_then_execute(self):
        self.assertEqual(self.decide('approve')['status'],'APPROVED')
        self.assertEqual(w.status(self.db)['ledger_count'],2)
        self.assertEqual(r.run(self.db,self.b['id'])['posted'],3)
        self.assertEqual(r.queue(self.db)['status'],'CLEAR')
    def test_wrong_digest_or_empty_reason(self):
        with self.assertRaises(ValueError):self.decide('approve',digest='wrong')
        with self.assertRaises(ValueError):self.decide('approve',reason=' ')
        self.assertEqual(r.queue(self.db)['items'][0]['status'],'READY')
    def test_reject_and_ack_not_release(self):
        self.assertEqual(self.decide('reject')['status'],'HOLD')
        self.assertEqual(self.decide('acknowledge')['status'],'HOLD')
        self.assertEqual(r.queue(self.db)['items'][0]['action'],'INVESTIGATE')
        for a in ('approve','resume','acknowledge'):
            with self.assertRaises(ValueError):self.decide(a)
        with self.assertRaises(ValueError):r.run(self.db,self.b['id'])
        self.assertEqual(w.status(self.db)['ledger_count'],2)
    def test_pause_requires_explicit_resume(self):
        self.decide('approve')
        self.assertEqual(r.run(self.db,self.b['id'],1)['status'],'PAUSED')
        with self.assertRaises(ValueError):r.run(self.db,self.b['id'])
        w.control(self.db,False)
        with self.assertRaises(ValueError):self.decide('resume')
        w.control(self.db,True)
        self.assertEqual(self.decide('resume')['status'],'APPROVED')
        self.assertEqual(r.run(self.db,self.b['id'])['posted'],3)
    def test_resume_conflict_hold(self):
        self.decide('approve');r.run(self.db,self.b['id'],1)
        with w.tx(self.db) as c:c.execute("DELETE FROM ledger WHERE transaction_id='TX-003'")
        self.assertEqual(self.decide('resume')['status'],'HOLD')
    def test_conflict_acknowledge(self):
        b=w.prepare(self.db,ROOT/'data/conflict.csv')
        self.assertEqual(self.decide('acknowledge',b)['status'],'HOLD')
        with self.assertRaises(ValueError):self.decide('approve',b)
if __name__=='__main__':unittest.main()
