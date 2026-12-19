import unittest,tempfile
from pathlib import Path
import benchmark as b
class OracleTests(unittest.TestCase):
    def test_fixture_counts(self):
        for n in b.SIZES:
            h,c,labels,q=b.fixture(n)
            self.assertEqual(len(c),n);self.assertEqual(len(h),2*n)
            self.assertEqual(len(q),7*n//10)
            self.assertEqual(labels.count("HISTORY_DUPLICATE"),2*n//10)
            self.assertEqual(labels.count("BATCH_DUPLICATE"),n//10)
    def test_independent_oracle_and_scan(self):
        h,c,l,q=b.fixture(10);e=b.expected(c,l,q)
        self.assertEqual(b.scan_reference(c,h),e)
        self.assertEqual(b.pipeline.classify(c,h),e)
        e["counts"]["READY"]+=1
        self.assertNotEqual(b.pipeline.classify(c,h),e)
    def test_invalid_and_conflict_oracle(self):
        h,c,l,q=b.fixture(10)
        for candidate,status in [(h[0][:-1]+("999999",),"CONFLICT"),(b.row(999)[:-1]+("0",),"INVALID")]:
            expected=b.expected(c+[candidate],l+[status],q)
            self.assertEqual(expected["status"],"HOLD")
            self.assertEqual(b.pipeline.classify(c+[candidate],h),expected)
            self.assertEqual(b.scan_reference(c+[candidate],h),expected)
    def test_reject_detects_missing_guard(self):
        with self.assertRaises(AssertionError):b.reject(lambda:None)
    def test_negative_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            r=b.negative_cases(Path(d))
            self.assertEqual({x["name"] for x in r},{"CONFLICT","INVALID","INTERRUPT_RESUME","STOP_RESUME"})
            self.assertTrue(all(x["status"]=="PASS" for x in r))
if __name__=="__main__":unittest.main()
