import json,tempfile,threading,unittest,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from http.server import HTTPServer
from excel_bridge import stage,compare,packet,check_packet
from pad_target import Practice,handler
from pipeline import HEADER,read_csv
ROOT=Path(__file__).resolve().parents[1]
C=ROOT/'data/current.csv';H=ROOT/'data/history.csv'
def simulated(c=C):
    s=stage(c,H);return {'status':s['expected_status'],'counts':s['expected_counts'],'queue':s['expected_queue']}
def send(base,r):
    data=urllib.parse.urlencode(dict(zip(HEADER,r))).encode()
    try:
        with urllib.request.urlopen(base+'/submit',data=data) as f:return f.status,f.read().decode()
    except urllib.error.HTTPError as e:return e.code,e.read().decode()
class TestPhase34(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=Path(self.tmp.name)/'pad.db'
    def test_oracle(self):
        a=simulated();s=compare(C,H,a);self.assertEqual(s['expected_counts']['READY'],3)
        self.assertEqual(sum(int(r[-1]) for r in s['expected_queue']),19)
    def test_changed_excel_queue(self):
        a=simulated();a['queue'][0][-1]='9'
        with self.assertRaises(ValueError):packet(C,H,a)
    def test_excel_counts_and_status(self):
        a=simulated();a['counts']['READY']=9
        with self.assertRaises(ValueError):compare(C,H,a)
        a=simulated();a['status']='HOLD'
        with self.assertRaises(ValueError):compare(C,H,a)
    def test_hold_no_packet(self):
        c=ROOT/'data/conflict.csv';a=simulated(c)
        self.assertEqual(a['status'],'HOLD');self.assertEqual(a['queue'],[])
        with self.assertRaises(ValueError):packet(c,H,a)
    def test_tampered_packet(self):
        p=packet(C,H,simulated());p['content']['queue'][0][-1]='9'
        with self.assertRaises(ValueError):check_packet(p)
    def test_http_flow_and_user_baseline(self):
        p=packet(C,H,simulated(),'PYTHON_SIMULATION_NOT_VBA')
        mock=Practice(self.db,p)
        server=HTTPServer(('127.0.0.1',0),handler(mock));t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            with urllib.request.urlopen(base+'/?id=TX-003') as f:self.assertIn('NOT_FOUND',f.read().decode())
            altered=p['content']['queue'][0].copy();altered[-1]='9'
            self.assertEqual(send(base,altered)[0],409)
            self.assertEqual(len(mock.rows()),2)
            for r in p['content']['queue']:
                self.assertIn('POSTED',send(base,r)[1])
                with urllib.request.urlopen(base+'/?id='+r[0]) as f:self.assertIn('FOUND',f.read().decode())
            self.assertIn('ALREADY_PRESENT',send(base,p['content']['queue'][0])[1])
            with urllib.request.urlopen(base+'/ledger.json') as f: rows=json.load(f)
            self.assertEqual([tuple(x) for x in rows],read_csv(ROOT/'tests/fixtures/accepted-history.csv'))
            self.assertEqual(len(Practice(self.db,p).rows()),5)
        finally:server.shutdown();server.server_close();t.join()
    def test_reject_other_packet(self):
        p=packet(C,H,simulated());Practice(self.db,p)
        p2=packet(C,H,simulated(),'OTHER')
        with self.assertRaises(ValueError):Practice(self.db,p2)
if __name__=='__main__':unittest.main()
