import contextlib, errno, json, os, sqlite3, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import job, planning, workflow as w
ROOT=Path(__file__).resolve().parents[1]
class JobTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.p=self.root/'job'
    def create(self):
        return job.create(self.p,ROOT/'data/history.csv',ROOT/'data/current.csv')
    def approve(self):
        self.create();job.decision(self.p,'approve','TEST','synthetic')
    def resume(self,p=None):
        return job.decision(p or self.p,'resume','TEST','synthetic recovery')
    def rows(self,p=None):
        with contextlib.closing(job.read_only((p or self.p)/'job.db')) as c:return c.execute('SELECT * FROM ledger ORDER BY date,transaction_id').fetchall()
    def oracle(self,p=None):
        from pipeline import read_csv
        self.assertEqual(self.rows(p),read_csv(ROOT/'tests/fixtures/accepted-history.csv'))
    def child_crash(self,kind):
        code='''import job,workflow as w,os,sys,contextlib
kind=sys.argv[2]
if kind=="after_commit":
    orig=w.row_transaction
    @contextlib.contextmanager
    def hook(c):
        with orig(c):yield
        os._exit(97)
    w.row_transaction=hook
else:
    orig=w.audit
    n=0
    def hook(c,b,event,**kw):
        global n
        if event=="CHECKPOINT":
            n+=1
            if n==2:os._exit(97)
        return orig(c,b,event,**kw)
    w.audit=hook
job.run(sys.argv[1])
'''
        r=subprocess.run([sys.executable,'-B','-c',code,str(self.p),kind],cwd=ROOT,capture_output=True,timeout=20)
        self.assertEqual(r.returncode,97,r.stderr.decode(errors='replace'))
    def test_preflight_low_resources_and_no_job(self):
        with patch.object(planning,'available_ram',return_value=0):
            r=self.create()
        self.assertEqual(r['status'],'HOLD');self.assertFalse(self.p.exists())
    def test_preflight_low_disk(self):
        with patch.object(planning.shutil,'disk_usage',return_value=type('Disk',(),{'free':0})()):
            r=self.create()
        self.assertEqual(r['status'],'HOLD');self.assertFalse(self.p.exists())
    def test_preflight_unknown_ram(self):
        with patch.object(planning,'available_ram',return_value=None):
            r=self.create()
        self.assertEqual(r['status'],'HOLD');self.assertFalse(self.p.exists())
    def test_preflight_estimate_over_budget(self):
        with patch.object(planning.time,'perf_counter',side_effect=[0,20]):
            # Patch affects the shared time module so isolate pilot workflow's calls.
            with patch.object(w,'execute',return_value={'status':'COMPLETED','posted':3}):
                # pilot validates exact posting count; mocked only to test budget decision
                r,_,_=planning.evaluate(ROOT/'data/history.csv',ROOT/'data/current.csv',self.root,1)
        self.assertEqual(r['status'],'HOLD')
    def test_preflight_conflict_preserves_input(self):
        r=job.create(self.p,ROOT/'data/history.csv',ROOT/'data/conflict.csv')
        self.assertEqual(r['status'],'HOLD');self.assertFalse(self.p.exists())
    def test_preflight_oversize_refused(self):
        s=self.root/'large.csv';s.write_bytes(b'x'*(planning.LIMIT_BYTES+1))
        with self.assertRaises(ValueError):job.create(self.p,ROOT/'data/history.csv',s)
        self.assertFalse(self.p.exists())
    def test_preflight_combined_limit(self):
        h=self.root/'history.csv';s=self.root/'source.csv'
        h.write_bytes(w.csv_bytes([(f'H-{i}','2026-01-01','X','Y','IN','1') for i in range(10000)]))
        s.write_bytes(w.csv_bytes([('NEW','2026-01-01','X','Y','IN','1')]))
        r=job.create(self.p,h,s);self.assertEqual(r['status'],'HOLD');self.assertFalse(self.p.exists())
    def test_no_approval_no_output(self):
        self.create()
        with self.assertRaises(ValueError):job.run(self.p)
        self.assertFalse((self.p/'result.zip').exists());self.assertEqual(len(self.rows()),2)
    def test_crash_after_commit(self):
        self.approve();self.child_crash('after_commit')
        self.assertEqual(job.state(self.p)['status'],'RECOVERY_REQUIRED')
        with self.assertRaises(ValueError):job.run(self.p)
        self.assertEqual(job.recover(self.p)['committed'],1)
        self.assertEqual(job.state(self.p)['status'],'PAUSED')
        self.resume();r=job.run(self.p)
        self.assertEqual((r['committed'],r['posted'],r['result']),(3,3,'VERIFIED'));self.oracle()
        self.assertEqual(job.run(self.p)['committed'],3)
    def test_crash_inside_transaction(self):
        self.approve();self.child_crash('inside')
        self.assertEqual(job.recover(self.p)['committed'],1)
        self.assertEqual(len(self.rows()),3)
        self.resume();job.run(self.p);self.oracle()
    def test_disk_full_export_recovery(self):
        self.approve()
        def fail(db,out):
            Path(out).write_bytes(b'partial')
            raise OSError(errno.ENOSPC,'injected no space')
        with patch.object(w,'evidence',side_effect=fail):
            with self.assertRaises(OSError):job.run(self.p)
        self.assertFalse((self.p/'result.zip').exists())
        self.assertEqual(job.state(self.p)['committed'],3)
        r=job.recover(self.p)
        self.assertEqual((r['result'],r['partial_files']),('VERIFIED',1));self.oracle()
    def test_backup_restore_requires_reconciliation(self):
        self.approve();r=job.run(self.p,1);self.assertEqual(r['status'],'PAUSED')
        b=self.root/'backup';self.assertEqual(job.backup(self.p,b)['status'],'BACKUP_VERIFIED')
        dest=self.root/'restored';self.assertEqual(job.restore(b,dest)['status'],'HOLD_RECONCILE')
        with self.assertRaises(ValueError):job.run(dest)
        job.reconcile(dest,'TEST','isolated snapshot only');self.resume(dest);job.run(dest);self.oracle(dest)
        self.assertEqual(len(self.rows()),3)
    def test_restore_no_bypass(self):
        self.approve()
        b=self.root/'backup';job.backup(self.p,b)
        dest=self.root/'restored';job.restore(b,dest)
        with self.assertRaises(ValueError):job.run(dest)
        self.assertEqual(len(self.rows(dest)),2)
    def test_periodic_backup_recoverable_checkpoint(self):
        self.approve();root=self.root/'auto';root.mkdir();job.configure_backup(self.p,root,1)
        job.run(self.p)
        snapshots={job.load(x/'backup.json')['committed']:x for x in root.iterdir() if (x/'backup.json').exists()}
        self.assertEqual(set(snapshots),{0,1,2,3})
        dest=self.root/'restored';r=job.restore(snapshots[1],dest)
        self.assertEqual((r['status'],r['committed']),('HOLD_RECONCILE',1))
        job.reconcile(dest,'TEST','synthetic snapshot');self.resume(dest);job.run(dest);self.oracle(dest)
    def test_backup_target_failure_stops_after_commit(self):
        self.approve();root=self.root/'auto';root.mkdir();job.configure_backup(self.p,root,1)
        orig=job.backup_locked;calls=0
        def fail(folder,dest):
            nonlocal calls
            calls+=1
            if calls==2:raise OSError(errno.ENOSPC,'injected backup failure')
            return orig(folder,dest)
        with patch.object(job,'backup_locked',fail):
            with self.assertRaises(OSError):job.run(self.p)
        self.assertEqual(job.recover(self.p)['committed'],1)
        self.assertFalse((self.p/'result.zip').exists())
        self.resume();job.run(self.p);self.oracle()
    def test_final_backup_failure_retry_without_reposting(self):
        self.approve();root=self.root/'auto';root.mkdir();job.configure_backup(self.p,root,100)
        orig=job.backup_locked;calls=0
        def fail(folder,dest):
            nonlocal calls
            calls+=1
            if calls==2:raise OSError(errno.ENOSPC,'injected final backup failure')
            return orig(folder,dest)
        with patch.object(job,'backup_locked',fail):
            with self.assertRaises(OSError):job.run(self.p)
        self.assertEqual(job.state(self.p)['committed'],3)
        r=job.recover(self.p)
        self.assertEqual((r['status'],r['committed'],r['result']),('COMPLETED',3,'VERIFIED'))
        self.assertTrue(any(job.load(q/'backup.json')['batch_status']=='COMPLETED' for q in root.iterdir()))
        self.oracle()
    def test_backup_forecast_refuses_low_space(self):
        self.create();root=self.root/'auto';root.mkdir()
        with patch.object(planning.shutil,'disk_usage',return_value=type('Disk',(),{'free':0})()):
            with self.assertRaises(ValueError):job.configure_backup(self.p,root,1)
        self.assertNotIn('backup_policy',job.load(self.p/'job.json'))
    def test_backup_never_directly_executable(self):
        self.approve();b=self.root/'backup';job.backup(self.p,b)
        with self.assertRaises(ValueError):job.run(b)
        self.assertEqual(len(self.rows(b)),2)
    def test_restore_interrupted_before_manifest_is_not_runnable(self):
        self.approve();b=self.root/'backup';job.backup(self.p,b)
        dest=self.root/'restored';orig=job.json_atomic
        def fail(path,data):
            if Path(path)==dest/'job.json':raise OSError('injected restore interruption')
            return orig(path,data)
        with patch.object(job,'json_atomic',fail):
            with self.assertRaises(OSError):job.restore(b,dest)
        self.assertFalse((dest/'job.json').exists())
        with self.assertRaises(FileNotFoundError):job.run(dest)
    def test_bad_backup_and_missing_disk(self):
        self.approve();b=self.root/'backup';job.backup(self.p,b)
        (b/'source.csv').write_bytes(b'bad')
        with self.assertRaises(ValueError):job.restore(b,self.root/'restored')
        self.assertFalse((self.root/'restored').exists())
        (self.p/'job.db').unlink()
        with self.assertRaises(ValueError):job.recover(self.p)
        self.assertFalse((self.p/'job.db').exists())
    def test_tampered_source_and_result(self):
        self.approve();job.run(self.p);original=(self.p/'result.zip').read_bytes()
        (self.p/'result.zip').write_bytes(b'tamper')
        with self.assertRaises(zipfile.BadZipFile):job.run(self.p)
        self.assertEqual((self.p/'result.zip').read_bytes(),b'tamper')
        (self.p/'result.zip').write_bytes(original);(self.p/'source.csv').write_bytes(b'changed')
        with self.assertRaises(ValueError):job.run(self.p)
    def test_lock_other_process(self):
        self.create()
        code="import job,sys;\ntry:\n with job.lock(sys.argv[1]): pass\nexcept ValueError: sys.exit(73)"
        with job.lock(self.p):
            r=subprocess.run([sys.executable,'-B','-c',code,str(self.p)],cwd=ROOT,capture_output=True)
        self.assertEqual(r.returncode,73)
    def test_time_budget_at_transaction_boundary(self):
        self.approve();m=job.load(self.p/'job.json')
        b=m['batch'];r=w.execute(self.p/'job.db',b,max_seconds=0.00000001)
        self.assertEqual((r['status'],r['posted']),('PAUSED',0))
        self.resume();job.run(self.p);self.oracle()
    def test_existing_job_no_overwrite(self):
        self.create();before=(self.p/'job.json').read_bytes()
        with self.assertRaises(ValueError):self.create()
        self.assertEqual(before,(self.p/'job.json').read_bytes())
if __name__=='__main__':unittest.main()
