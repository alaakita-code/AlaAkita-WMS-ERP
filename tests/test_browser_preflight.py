import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import browser_preflight as bp
READY={'status':'READY','browser':'Chromium','attempts':[]}
MISSING={'status':'HOLD','reason':'NO_LAUNCHABLE_BROWSER','attempts':[]}
NO_PW={'status':'HOLD','reason':'PLAYWRIGHT_MISSING','attempts':[]}
OK={'exit_code':0,'reason':'OK'}
DENIED={'exit_code':1,'reason':'DOWNLOAD_DENIED'}
class BrowserPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def gate(self,*,repair=True,retry=False):
        return bp.gate(self.root/('out'+str(len(list(self.root.glob('out*'))))),repair,retry,self.root)[0]
    @patch.object(bp,'command')
    @patch.object(bp,'check_runtime',return_value=READY)
    def test_healthy_skips_install(self,probe,cmd):
        self.assertEqual(self.gate()['status'],'READY');cmd.assert_not_called()
    @patch.object(bp,'command')
    @patch.object(bp,'check_runtime',return_value=MISSING)
    def test_offline_never_installs(self,probe,cmd):
        self.assertEqual(self.gate(repair=False)['reason'],'OFFLINE_OR_REPAIR_DISABLED');cmd.assert_not_called()
    @patch.object(bp,'command')
    @patch.object(bp,'free_on',return_value=0)
    @patch.object(bp,'check_runtime',return_value=MISSING)
    def test_low_disk(self,probe,disk,cmd):
        self.assertEqual(self.gate()['reason'],'INSTALL_DISK_LOW');cmd.assert_not_called()
    @patch.object(bp,'command',return_value=OK)
    @patch.object(bp,'free_on',return_value=2*1024**3)
    @patch.object(bp,'check_runtime',side_effect=[MISSING,READY])
    def test_install_then_launch(self,probe,disk,cmd):
        self.assertEqual(self.gate()['reason'],'REPAIRED_BROWSER')
        self.assertEqual(cmd.call_count,1);self.assertIn('chromium',cmd.call_args.args[0])
    @patch.object(bp,'command',return_value=OK)
    @patch.object(bp,'free_on',return_value=2*1024**3)
    @patch.object(bp,'check_runtime',return_value=MISSING)
    def test_install_success_without_launch_is_hold(self,probe,disk,cmd):
        self.assertEqual(self.gate()['status'],'HOLD')
    @patch.object(bp,'command',return_value=DENIED)
    @patch.object(bp,'free_on',return_value=2*1024**3)
    @patch.object(bp,'check_runtime',return_value=MISSING)
    def test_denied_no_repeat_until_explicit_retry(self,probe,disk,cmd):
        self.assertEqual(self.gate()['reason'],'DOWNLOAD_DENIED')
        self.assertEqual(self.gate()['reason'],'PREVIOUS_DOWNLOAD_DENIED')
        self.assertEqual(cmd.call_count,1)
        self.assertEqual(self.gate(retry=True)['reason'],'DOWNLOAD_DENIED')
        self.assertEqual(cmd.call_count,2)
    @patch.object(bp,'command')
    @patch.object(bp,'check_runtime',return_value=READY)
    def test_recovered_environment_probed_even_with_marker(self,probe,cmd):
        marker=self.root/'.browser-state/download-denied.json';marker.parent.mkdir();marker.write_text('{}')
        self.assertEqual(self.gate()['status'],'READY');cmd.assert_not_called()
    @patch.object(bp,'command',return_value=OK)
    @patch.object(bp,'free_on',return_value=2*1024**3)
    @patch.object(bp,'check_runtime',side_effect=[NO_PW,READY])
    def test_missing_playwright_isolated_install(self,probe,disk,cmd):
        self.assertEqual(self.gate()['reason'],'REPAIRED_PLAYWRIGHT')
        self.assertEqual(cmd.call_count,2)
        self.assertIn('venv',cmd.call_args_list[0].args[0])
        self.assertIn(bp.PIN,cmd.call_args_list[1].args[0])
    @patch.object(bp,'command')
    @patch.object(bp,'check_runtime',side_effect=[MISSING,READY])
    def test_cached_venv_reused(self,probe,cmd):
        exe=bp.venv_python(self.root/'.venv-browser');exe.parent.mkdir(parents=True);exe.touch()
        self.assertEqual(self.gate()['reason'],'CACHED_BROWSER');cmd.assert_not_called()
    def test_redacted_classifications(self):
        self.assertEqual(bp.classify('403 Forbidden. Calls to this URL are not allowed.'),'DOWNLOAD_DENIED')
        self.assertEqual(bp.classify('/usr/lib/chromium/chromium: not found'),'MISSING_EXECUTABLE')
        self.assertEqual(bp.classify('Host system is missing dependencies'),'MISSING_OS_DEPENDENCIES')
        self.assertEqual(bp.classify('Permission denied'),'PERMISSION_DENIED')
if __name__=='__main__':unittest.main()
