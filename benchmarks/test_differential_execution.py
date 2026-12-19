import random,tempfile,unittest,sqlite3,json
from pathlib import Path
from contextlib import closing
import benchmark as b
import reference_workflow as old
import workflow as new

def snapshot(db):
    with closing(sqlite3.connect(db)) as c:
        return {'ledger':b.data_snapshot(db),
            'checkpoints':c.execute('SELECT batch_id,transaction_id,result FROM checkpoints ORDER BY batch_id,transaction_id').fetchall(),
            'audit':c.execute('SELECT batch_id,event,details FROM audit ORDER BY seq').fetchall(),
            'batches':c.execute('SELECT id,status,queue,counts,approval_sha256,error FROM batches ORDER BY id').fetchall()}
class DifferentialTests(unittest.TestCase):
    def test_seeded_scenarios(self):
        rng=random.Random(2412)
        for i in range(24):
            with self.subTest(seed_case=i),tempfile.TemporaryDirectory() as t:
                p=Path(t);h,c,labels,q=b.fixture(10)
                rng.shuffle(c)
                mode=i%6
                if mode==1:c.append(h[0][:-1]+('999999',))
                if mode==2:c.append(b.row(999)[:-1]+('0',))
                if mode==3:c=h[:2]
                b.write_csv(p/'h.csv',h);b.write_csv(p/'c.csv',c)
                expected=b.scan_reference(c,h)
                outcomes=[]
                for impl,name in [(old,'old'),(new,'new')]:
                    db=p/(name+'.db');impl.init(db,p/'h.csv')
                    r=impl.prepare(db,p/'c.csv');self.assertEqual(r['status'],expected['status'])
                    if r['status']=='READY':
                        self.assertEqual([tuple(x) for x in r['queue']],expected['queue'])
                        impl.approve(db,r['id'],r['approval_sha256'])
                        if mode==4:
                            paused=impl.execute(db,r['id'],fail_after=2);self.assertEqual(paused['status'],'PAUSED')
                            impl.control(db,False)
                            self.assertEqual(impl.execute(db,r['id'])['status'],'PAUSED')
                            impl.control(db,True)
                        if mode==5:
                            # Concurrent identical existing transaction, no duplicate write.
                            with impl.tx(db) as con:con.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',r['queue'][0])
                        self.assertEqual(impl.execute(db,r['id'])['status'],'COMPLETED')
                        self.assertEqual(impl.execute(db,r['id'])['status'],'COMPLETED')
                        b.check_ledger(db,h+expected['queue'])
                    else:b.check_ledger(db,h)
                    outcomes.append(snapshot(db))
                self.assertEqual(*outcomes)
if __name__=='__main__':unittest.main()
