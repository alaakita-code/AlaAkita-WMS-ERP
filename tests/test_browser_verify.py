import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile,io,csv
import browser_verify as v

class GateTests(unittest.TestCase):
    def test_missing_candidates(self):
        with patch.object(v.shutil,"which",return_value=None),patch.object(v.Path,"is_file",return_value=False):
            self.assertEqual(list(v.candidates()),[])
    def test_existing_candidate_and_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"browser";p.touch()
            with patch.object(v.shutil,"which",return_value=None):
                self.assertEqual([x for x in v.candidates(str(p),str(p)) if x[1]==str(p.resolve())],[("指定瀏覽器",str(p.resolve()))])
    def test_csv_exact_and_negative(self):
        rows=v.evidence_rows();f=io.StringIO();csv.writer(f).writerows(rows)
        raw=f.getvalue().encode("utf-8-sig");v.compare_csv(raw,rows)
        with self.assertRaises(AssertionError):v.compare_csv(raw[3:],rows)
        with self.assertRaises(AssertionError):v.compare_csv(raw,rows[:-1])
        with self.assertRaises(AssertionError):v.compare_csv(raw.replace(b"PASS",b"FAIL",1),rows)
class ClipboardTests(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(v.compare_clipboard("cd lab\npython -X utf8 verify.py","cd lab\npython -X utf8 verify.py")["raw_equal"])
    def test_windows_newlines_reproduce_legacy_failure(self):
        expected="cd lab\npython -X utf8 verify.py"
        actual=expected.replace("\n","\r\n")
        self.assertNotEqual(expected,actual) # reproduces old assertion with CRLF data
        self.assertTrue(v.compare_clipboard(expected,actual)["newline_normalized"])
    def test_reject_mismatches(self):
        expected="cd lab\npython -X utf8 verify.py"
        for actual in ("",expected+" ",expected+"\n",expected.replace("verify.py","other.py"),expected.replace("\n","\r")):
            with self.subTest(actual=actual):
                with self.assertRaises(v.ClipboardMismatch):v.compare_clipboard(expected,actual)
    def test_diagnostics_no_clipboard_text(self):
        with self.assertRaises(v.ClipboardMismatch) as cm:v.compare_clipboard("a\nb","unrelated confidential text")
        self.assertNotIn("unrelated",str(cm.exception.details))
        self.assertEqual(cm.exception.details["expected"]["lf_only"],1)
if __name__=="__main__":unittest.main()
