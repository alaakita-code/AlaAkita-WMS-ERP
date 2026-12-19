"""One command: local verification, benchmark, synthetic operator demo and browser gates."""
import argparse,datetime as dt,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true',help='subset of performance sizes, not full verification');a=p.parse_args()
    out=ROOT/'reports'/('verify-v2-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True,exist_ok=False)
    report={'version':'2.0.0','scope':'isolated synthetic local lab; no real ERP or human approval','mode':'QUICK' if a.quick else 'FULL',
            'status':'HOLD','python':sys.version.split()[0],'checks':[],'production_erp':'HOLD','human_time':'NOT RUN','browser':'NOT RUN'}
    code=2
    def record(name,status,exit_code,**extra):
        report['checks'].append({'name':name,'status':status,'exit_code':exit_code,**extra})
        print(f'{name}: {status}',flush=True)
    def run(name,args,cwd=ROOT,optional=False,defer_failure=False):
        proc=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace',timeout=240)
        (out/(name+'.txt')).write_text(proc.stdout,encoding='utf-8')
        status='PASS' if proc.returncode==0 else 'HOLD' if proc.returncode==2 and optional else 'FAILED'
        extra={}
        match=re.search(r'Ran (\d+) tests? in ',proc.stdout)
        if match:extra['unit_tests']=int(match.group(1))
        record(name,status,proc.returncode,**extra)
        if status=='FAILED' and not defer_failure:raise RuntimeError(name)
        return status
    py=[sys.executable,'-B','-X','utf8']
    try:
        if sys.version_info<(3,10) or shutil.disk_usage(ROOT).free<64*2**20:
            report['reason']='Python 3.10+ and 64 MiB free disk required';return code
        if not shutil.which('node'):
            report['reason']='Node.js unavailable; JS regression required, no installation attempted';return code
        state=run('python-regression',py+['verify.py'],ROOT/'lab',defer_failure=True)
        # Resolve both the success and failure receipts; preserve the actual unit log pointer.
        output=(out/'python-regression.txt').read_text(encoding='utf-8')
        m=re.search(r'^Report: (.+)$',output,re.MULTILINE)
        if m:
            report_path=Path(m.group(1).strip()).resolve()
            base=(ROOT/'lab/reports').resolve()
            folder=report_path.parent.parent if report_path.parent.name=='scenario' else report_path.parent
            if folder.parent==base and re.fullmatch(r'run-\d{8}-\d{6}-[a-f0-9]{8}',folder.name):
                check=report['checks'][-1]
                logfile=folder/'unit-tests.txt'
                check['lab_report']=report_path.relative_to(ROOT).as_posix()
                if logfile.is_file():
                    check['unit_log']=logfile.relative_to(ROOT).as_posix()
                    log=logfile.read_text(encoding='utf-8')
                    match=re.search(r'Ran (\d+) tests? in ',log)
                    if match:check['unit_tests']=int(match.group(1))
                    if state!='PASS':
                        check['failed_tests']=[line[:200] for line in log.splitlines() if line.startswith(('FAIL: test_','ERROR: test_','FAILED ('))]
                summary=folder/'summary.json'
                if summary.is_file():
                    scenario=json.loads(summary.read_text(encoding='utf-8'))
                    check['scenario_passed']=scenario['passed'];check['scenario_total']=len(scenario['cases'])
        if state!='PASS':raise RuntimeError('python-regression')
        run('benchmark-unit',py+['-m','unittest','discover','-s','benchmarks','-p','test_*.py','-v'])
        run('browser-gate-unit',py+['-m','unittest','discover','-s','tests','-p','test_browser_verify.py','-v'])
        run('js-differential',['node','tests/browser_logic.cjs'],ROOT/'lab')
        run('js-state',['node','tests/browser_state.cjs'],ROOT/'lab')
        run('js-portfolio',['node','tests/portfolio-ui.cjs'])
        run('operator-demo',py+['lab/demo_v2.py','--out',str(out/'demo')])
        demo=json.loads((out/'demo/demo.json').read_text(encoding='utf-8'))
        report['checks'][-1]['case_count']=len(demo['cases'])
        sys.path.insert(0,str(ROOT/'benchmarks'))
        import compare_execution as compare
        sizes=(10,100) if a.quick else compare.b.SIZES
        result=compare.run(out/'comparison',sizes)
        record('performance-comparison','PASS' if result==0 else 'FAILED',result,sizes=list(sizes))
        if result:raise RuntimeError('performance-comparison')
        for name,script in [('original-browser','tests/browser_verify.py'),('study-browser','tests/study_browser_verify.py'),('v2-browser','tests/v2_browser_verify.py')]:
            run(name,py+[script],optional=True)
        report['browser']='HOLD' if any(c['status']=='HOLD' for c in report['checks']) else 'PASS'
        report['status']='QUICK_VERIFIED_LOCAL' if a.quick else 'VERIFIED_LOCAL'
        # Optional browser gate is never claimed as passed by a local-success code.
        code=0
    except KeyboardInterrupt:report['status']='HOLD';report['reason']='interrupted';code=2
    except Exception as e:report['status']='FAILED';report['reason']=type(e).__name__+': '+str(e);code=1
    finally:
        report['exit_code']=code
        (out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(f"{report['status']} | browser {report['browser']} | exit {code} | {out.relative_to(ROOT).as_posix()}/verification.json")
    return code
if __name__=='__main__':sys.exit(main())
