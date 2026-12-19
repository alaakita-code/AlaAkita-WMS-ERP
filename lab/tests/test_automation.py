import tempfile
import unittest
from pathlib import Path
from automation import compare_transaction, run_suite, execute_batch, LocalERP, OracleFailure
from pipeline import HEADER

BASE = ("TX-003","2026-12-01","TPE-001","ANT-01","IN","4")

class AutomationTests(unittest.TestCase):
    def test_independent_field_mutations(self):
        for i, value in enumerate(("TX-999","2026-12-09","TPE-002","ANT-02","OUT","40")):
            changed=list(BASE); changed[i]=value
            self.assertEqual(compare_transaction(BASE,tuple(changed)), "CONFLICT_"+HEADER[i])
        self.assertIsNone(compare_transaction(BASE,BASE))
    def test_wrong_shape_fails_closed(self):
        with self.assertRaises(ValueError):
            compare_transaction(BASE,BASE[:-1])
    def test_suite_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"new"
            r=run_suite(out)
            self.assertEqual(r["status"],"VERIFIED")
            self.assertGreaterEqual(len(r["cases"]),12)
            self.assertTrue(all(x["status"]=="PASS" for x in r["cases"]))
            self.assertTrue((out/"audit.csv").exists())
            self.assertTrue((out/"report.html").exists())
            with self.assertRaises(FileExistsError):
                run_suite(out)
    def test_batch_conflict_prevents_any_post(self):
        class Fake:
            def __init__(self): self.posts=[]
            def query(self, row): return ("NOT_FOUND",None) if row[0]=="TX-004" else ("FOUND",BASE[:-1]+("99",))
            def post(self,row): self.posts.append(row); return "POSTED"
        f=Fake()
        result=execute_batch(f,[("TX-004","2026-12-02","TPE-002","SFP-10G","OUT","3"),BASE])
        self.assertEqual(result[-1]["result"],"CONFLICT_quantity")
        self.assertEqual(f.posts,[])
    def test_failed_ack_not_success_or_retry(self):
        class Fake:
            calls=0
            def query(self,row): return ("NOT_FOUND",None)
            def post(self,row): self.calls+=1; return "TEST_UNKNOWN"
        f=Fake()
        result=execute_batch(f,[BASE])
        self.assertEqual(result[-1]["result"],"POST_STATUS_UNKNOWN")
        self.assertEqual(f.calls,1)
