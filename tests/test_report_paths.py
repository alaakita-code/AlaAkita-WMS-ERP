"""Contract: accept Windows/POSIX output, never accept traversal or ambiguous reports."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from report_paths import report_path
class ReportPathsTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.rel='reports/verify-v2-20261219-170648-217507/verification.json'
        self.path=self.root/self.rel;self.path.parent.mkdir(parents=True);self.path.write_text('{}')
    def test_posix(self):
        self.assertEqual(report_path(self.root,'VERIFIED | exit 0 | '+self.rel,'v2'),self.path)
    def test_windows_mixed(self):
        s=self.rel.replace('/verify','\\verify')+'\r\n'
        self.assertEqual(report_path(self.root,'VERIFIED | exit 0 | '+s,'v2'),self.path)
    def test_windows_all(self):
        self.assertEqual(report_path(self.root,'VERIFIED | exit 0 | '+self.rel.replace('/','\\'),'v2'),self.path)
    def test_missing_or_wrong_stage(self):
        for s in ('',self.rel.replace('v2','v3'),'x | reports/verify-v2-20261219-170648-217508/verification.json'):
            with self.subTest(s=s):
                with self.assertRaises(ValueError):report_path(self.root,s,'v2')
    def test_traversal_and_absolute(self):
        for s in ('reports/verify-v2-20261219-170648-217507/../verification.json','C:\\'+self.rel,'../../'+self.rel):
            with self.assertRaises(ValueError):report_path(self.root,'x | '+s,'v2')
    def test_duplicate_report(self):
        with self.assertRaises(ValueError):report_path(self.root,'x | '+self.rel+'\ny | '+self.rel,'v2')
class FailurePropagationTest(unittest.TestCase):
    def test_v3_retains_failed_child(self):
        import json,subprocess
        from unittest.mock import patch
        import verify_v3 as v
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);path=root/'reports/verify-v2-20261219-170648-217507/verification.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'checks':[{'name':'benchmark-unit','status':'FAILED','exit_code':1}],'reason':'RuntimeError: benchmark-unit'}),encoding='utf-8')
            result=subprocess.CompletedProcess([],1,stdout='FAILED | exit 1 | reports\\verify-v2-20261219-170648-217507/verification.json\r\n')
            with patch.object(v,'ROOT',root),patch.object(v.planning,'resources',return_value={'status':'READY'}),patch.object(v.shutil,'which',return_value='node'),patch.object(v.subprocess,'run',return_value=result),patch.object(sys,'argv',['verify_v3.py']):
                self.assertEqual(v.main(),1)
            r=json.loads(next((root/'reports').glob('verify-v3-*/verification.json')).read_text(encoding='utf-8'))
            self.assertEqual(r['status'],'FAILED')
            self.assertEqual(r['reason'],'RuntimeError: benchmark-unit')
            self.assertEqual(r['checks'][-1]['name'],'v2/benchmark-unit')
            self.assertEqual(r['checks'][-1]['status'],'FAILED')
if __name__=='__main__':unittest.main()
