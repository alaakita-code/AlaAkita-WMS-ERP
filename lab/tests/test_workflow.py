import json,tempfile,unittest,zipfile
from pathlib import Path
from pipeline import read_csv
from workflow import init,prepare,approve,execute,status,control,scan,evidence,verify_evidence,verify_web,sha,tx
ROOT=Path(__file__).resolve().parents[1]
class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name);self.db=self.dir/'workflow.db'
        init(self.db,ROOT/'data/history.csv')
    def prep(self):
        return prepare(self.db,ROOT/'data/current.csv')
    def approved(self):
        b=self.prep();return approve(self.db,b['id'],b['approval_sha256'])
    def test_approval_gate(self):
        r=self.prep()
        with self.assertRaises(ValueError):execute(self.db,r['id'])
        with self.assertRaises(ValueError):approve(self.db,r['id'],'wrong')
        self.assertEqual(status(self.db)['ledger_count'],2)
    def test_resume_and_independent_user_fixture(self):
        b=self.approved();r=execute(self.db,b['id'],1)
        self.assertEqual((r['status'],r['posted'],r['ledger_count']),('PAUSED',1,3))
        r=execute(self.db,b['id'])
        self.assertEqual((r['status'],r['posted'],r['ledger_count']),('COMPLETED',3,5))
        self.assertEqual(execute(self.db,b['id'])['posted'],3)
        self.assertEqual(self.prep()['id'],b['id'])
        pack=self.dir/'proof.zip';self.assertEqual(evidence(self.db,pack)['checkpoints'],3)
        import csv,io
        with zipfile.ZipFile(pack) as z:
            rows=list(csv.reader(io.StringIO(z.read('ledger.csv').decode('utf-8-sig'))))[1:]
        self.assertEqual([tuple(r) for r in rows],read_csv(ROOT/'tests/fixtures/accepted-history.csv'))
        logs=json.loads((ROOT/'tests/fixtures/accepted-audit.json').read_text(encoding="utf-8"))
        ids=[i for e in logs if e['event']=='模擬入帳' for i in e['details']['ids']]
        self.assertEqual([x['transaction_id'] for x in r['checkpoints']],ids)
    def test_hold(self):
        b=prepare(self.db,ROOT/'data/conflict.csv')
        self.assertEqual(b['status'],'HOLD');self.assertEqual(b['queue'],[])
        with self.assertRaises(ValueError):approve(self.db,b['id'],b['approval_sha256'])
        self.assertEqual(status(self.db)['ledger_count'],2)
    def test_stop(self):
        b=self.approved();control(self.db,False)
        self.assertEqual(execute(self.db,b['id'])['status'],'PAUSED')
        self.assertEqual(status(self.db)['ledger_count'],2)
        control(self.db,True);self.assertEqual(execute(self.db,b['id'])['status'],'COMPLETED')
    def test_source_tamper(self):
        b=self.approved()
        with tx(self.db) as c:c.execute('UPDATE batches SET raw=? WHERE id=?',(b'changed',b['id']))
        self.assertEqual(execute(self.db,b['id'])['status'],'HOLD')
        self.assertEqual(status(self.db)['ledger_count'],2)
    def test_conflict_after_pause(self):
        b=self.approved();execute(self.db,b['id'],1)
        with tx(self.db) as c:c.execute("INSERT INTO ledger VALUES('TX-004','2026-12-02','TPE-002','SFP-10G','OUT','9')")
        r=execute(self.db,b['id'])
        self.assertEqual((r['status'],r['posted'],r['ledger_count']),('HOLD',1,4))
    def test_scan_notice(self):
        inbox=self.dir/'inbox';inbox.mkdir()
        for n in ('current','conflict'):(inbox/(n+'.csv')).write_bytes((ROOT/'data'/(n+'.csv')).read_bytes())
        (inbox/'invalid.csv').write_text('bad header',encoding='utf-8')
        notice=self.dir/'notice.jsonl';r=scan(self.db,inbox,notice)
        self.assertEqual(r['status'],'HOLD');self.assertEqual(len(r['files']),3)
        self.assertEqual(json.loads(notice.read_text(encoding="utf-8"))['mode'],'PREPARE_ONLY')
        self.assertEqual(status(self.db)['ledger_count'],2)
    def test_evidence_tamper(self):
        b=self.approved();execute(self.db,b['id']);p=self.dir/'proof.zip'
        evidence(self.db,p)
        bad=self.dir/'bad.zip'
        with zipfile.ZipFile(p) as a,zipfile.ZipFile(bad,'w') as z:
            for k in a.namelist():z.writestr(k,b'changed' if k=='ledger.csv' else a.read(k))
        with self.assertRaises(ValueError):verify_evidence(bad)
    def test_same_row_elsewhere(self):
        b=self.approved()
        with tx(self.db) as c:c.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',b['queue'][0])
        r=execute(self.db,b['id'])
        self.assertEqual((r['status'],r['posted'],r['ledger_count']),('COMPLETED',2,5))
        self.assertEqual(r['checkpoints'][0]['result'],'ALREADY_PRESENT')
    def test_malformed_and_empty(self):
        p=self.dir/'bad.csv';p.write_bytes(b'bad')
        self.assertEqual(prepare(self.db,p)['status'],'HOLD')
        p.write_text('transaction_id,date,site,sku,direction,quantity\n',encoding='utf-8')
        self.assertEqual(prepare(self.db,p)['status'],'EMPTY')
    def test_checkpoint_tamper(self):
        b=self.approved();execute(self.db,b['id'],1)
        with tx(self.db) as c:c.execute("DELETE FROM ledger WHERE transaction_id='TX-003'")
        self.assertEqual(execute(self.db,b['id'])['status'],'HOLD')
    def test_web_evidence(self):
        snapshot={'ledger_csv':(ROOT/'tests/fixtures/accepted-history.csv').read_text(encoding='utf-8-sig'),'ledger_count':5,'audit':json.loads((ROOT/'tests/fixtures/accepted-audit.json').read_text(encoding="utf-8"))}
        payload=json.dumps(snapshot,ensure_ascii=False)
        p=self.dir/'web.json';p.write_text(json.dumps({'payload':payload,'sha256':sha(payload.encode())}),encoding='utf-8')
        self.assertEqual(verify_web(p)['status'],'VERIFIED')
        p.write_text(json.dumps({'payload':payload,'sha256':None}),encoding='utf-8')
        self.assertEqual(verify_web(p)['status'],'HOLD')
        p.write_text(json.dumps({'payload':payload,'sha256':'bad'}),encoding='utf-8')
        with self.assertRaises(ValueError):verify_web(p)
    def test_init_not_repeat(self):
        with self.assertRaises(ValueError):init(self.db,ROOT/'data/history.csv')
if __name__=='__main__':unittest.main()
