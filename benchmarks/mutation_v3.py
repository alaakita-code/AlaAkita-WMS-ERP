"""Targeted critical-rule mutation testing; exclusively temporary source copies."""
import argparse,datetime as dt,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MUTANTS=[
 ('M01_APPROVAL','workflow.py',"if r['status'] not in ('APPROVED','PAUSED','COMPLETED') or (r['status']=='PAUSED' and not allow_paused):","if False:",'test_workflow.WorkflowTest.test_approval_gate'),
 ('M02_EXTERNAL_CHANGE','workflow.py','or current_version!=version:',':','test_execution_cache.CacheTests.test_external_conflict_between_rows'),
 ('M03_DEDUP','workflow.py',"if item[0] in known: result='ALREADY_PRESENT'","if False: result='ALREADY_PRESENT'",'test_execution_cache.CacheTests.test_identical_external_row_between_rows'),
 ('M04_ATOMIC_AUDIT','workflow.py',"audit(c,b,'CHECKPOINT',transaction_id=item[0],result=result)","pass  # mutation: omit audit",'test_execution_cache.CacheTests.test_atomic_checkpoint_failure_rolls_back'),
 ('M05_RESUME_GATE','workflow.py'," or (r['status']=='PAUSED' and not allow_paused)","",'test_execution_cache.CacheTests.test_strict_resume_gate_between_rows'),
 ('M06_SOURCE_HASH','job.py',"or digest(p)!=m[key]:raise ValueError('封存輸入不符，勿覆寫或重送')",":raise ValueError('封存輸入不符，勿覆寫或重送')",'test_job_v3.JobTests.test_tampered_source_and_result'),
 ('M07_RESTORE_GATE','job.py',"if m['reconcile_required']:raise ValueError('還原工作需先核對備份範圍，不得直接續跑')","if False:raise ValueError('test mutant')",'test_job_v3.JobTests.test_restore_no_bypass'),
 ('M08_RAM_GATE','planning.py',"and free>=bytes_required and ram is not None and ram>=MIN_RAM","and free>=bytes_required",'test_job_v3.JobTests.test_preflight_low_resources_and_no_job'),
 ('M09_DISK_GATE','planning.py','and free>=bytes_required','', 'test_job_v3.JobTests.test_preflight_low_disk'),
]
# Use exact source anchors and selected existing test; killed only when a clean baseline passes
# and the mutant produces explicit test failure/error, not import/syntax/runner failure.
def execute(lab,target):
    env=dict(os.environ);env['PYTHONPATH']=str(lab/'tests')+os.pathsep+str(lab)
    proc=subprocess.run([sys.executable,'-B','-m','unittest',target,'-v'],cwd=lab,env=env,
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=30)
    return proc.returncode,proc.stdout
def run(out):
    out.mkdir(parents=True,exist_ok=False)
    records=[]
    for ident,file,anchor,replacement,target in MUTANTS:
        with tempfile.TemporaryDirectory(prefix='mutation-') as t:
            lab=Path(t)/'lab';shutil.copytree(ROOT/'lab',lab,ignore=shutil.ignore_patterns('reports','__pycache__'))
            code,log=execute(lab,target)
            (out/(ident+'-baseline.txt')).write_text(log,encoding='utf-8')
            if code!=0 or 'Ran 1 test' not in log:
                records.append({'id':ident,'status':'BASELINE_FAILED','test':target});continue
            p=lab/file;s=p.read_text(encoding='utf-8')
            if s.count(anchor)!=1:
                records.append({'id':ident,'status':'INVALID_MUTANT','test':target});continue
            changed=s.replace(anchor,replacement,1)
            try:compile(changed,file,'exec')
            except SyntaxError:
                records.append({'id':ident,'status':'INVALID_MUTANT','test':target});continue
            p.write_text(changed,encoding='utf-8')
            code,log=execute(lab,target)
            (out/(ident+'-mutant.txt')).write_text(log,encoding='utf-8')
            status='SURVIVED' if code==0 else 'KILLED' if code==1 and 'Ran 1 test' in log and ('FAIL:' in log or 'ERROR:' in log) and '_FailedTest' not in log else 'RUNNER_ERROR'
            records.append({'id':ident,'status':status,'test':target,'baseline_exit':0,'mutant_exit':code,
                            'detector':'assertion_or_runtime_error' if status=='KILLED' else None})
    report={'scope':'targeted critical guards; temporary source copies, not full mutation coverage','status':'PASS' if all(r['status']=='KILLED' for r in records) else 'FAILED',
            'records':records,'killed':sum(r['status']=='KILLED' for r in records),'total':len(records)}
    (out/'mutation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2));return 0 if report['status']=='PASS' else 1
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path);a=p.parse_args()
    sys.exit(run(a.out or ROOT/'reports'/('mutation-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))))
