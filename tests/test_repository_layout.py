import contextlib
import hashlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import run
class Layout(unittest.TestCase):
    def test_root(self):
        self.assertEqual({p.name for p in ROOT.iterdir() if p.is_file() and not p.name.startswith('.')}, {'README.md','AGENTS.md','CHANGELOG.md','VERSION'})
        self.assertFalse((ROOT/'analysis').exists())
        self.assertTrue((ROOT/'docs/analysis').is_dir())
    def test_routes(self):
        for name, target in run.COMMANDS.items():
            self.assertTrue((ROOT/target).is_file())
            with patch.object(run.subprocess,'call',return_value=2) as call:
                self.assertEqual(run.main([name,'--example','with space']),2)
                call.assert_called_once_with([sys.executable,'-B','-X','utf8',str(ROOT/target),'--example','with space'],cwd=ROOT)
    def test_help_and_alias(self):
        with patch.object(run.subprocess,'call',return_value=0) as call, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run.main([]),0)
            self.assertEqual(run.main(['invalid']),2)
            call.assert_not_called()
            self.assertEqual(run.main(['verify-v3']),0)
            self.assertIn('verify_v3_1.py',call.call_args.args[0][-1])
    def test_frozen_public(self):
        expected={'index.html':'a7871425b6e4e4df5bad104b55d292f30d1d093148f8f51f21fe5f1b78f3bd3c','project-evidence.json':'fe2375796ba94bac73bd59f5d92e3000df734bb3b36ad62d6c7eeba2587d3424','verification.json':'3b3f9002a37c2013d6d6ec04da9fa40a872caa20e3628f6748a3dbca07179ea6'}
        for name,sha in expected.items():
            self.assertEqual(hashlib.sha256((ROOT/'public/release'/name).read_bytes()).hexdigest(),sha)
if __name__=='__main__':unittest.main()
