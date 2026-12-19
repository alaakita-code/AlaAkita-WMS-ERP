"""Release gate: browser preflight precedes costly tests; full verifies all views."""
import argparse,datetime,json,re,shutil,subprocess,sys
from pathlib import Path
import browser_preflight as bp
from report_paths import report_path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--offline',action='store_true',help='no dependency download')
    p.add_argument('--retry-browser',action='store_true',help='retry once after network denial')
    p.add_argument('--core-only',action='store_true',help='explicit isolated nonbrowser verification')
    p.add_argument('--quick',action='store_true')
    a=p.parse_args()
    out=ROOT/'reports'/('verify-v3.1-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True)
    report={'version':'3.0.2','status':'HOLD','scope':'core-only' if a.core_only else 'full','browser':'NOT RUN','checks':[]}
    code=2
    try:
        if sys.version_info<(3,10) or not shutil.which('node'):
            report['reason']='Python 3.10+ and Node.js required';return code
        node=subprocess.run(['node','--version'],capture_output=True,text=True,timeout=10)
        if node.returncode!=0:report['reason']='Node cannot start';return code
        sys.path.insert(0,str(ROOT/'lab'))
        from planning import resources
        report['resources']=resources(ROOT,128*1024**2)
        if report['resources']['status']!='READY':report['reason']='RESOURCE_GATE';return code
        gate_tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_browser_preflight.py','-v'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
        (out/'gate-tests.log').write_text(gate_tests.stdout+gate_tests.stderr,encoding='utf-8')
        report['checks'].append({'name':'browser-preflight-unit','status':'PASS' if gate_tests.returncode==0 else 'FAILED','exit_code':gate_tests.returncode})
        if gate_tests.returncode:report['status']='FAILED';code=1;return code
        paths_tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_report_paths.py','-v'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
        (out/'report-path-tests.log').write_text(paths_tests.stdout+paths_tests.stderr,encoding='utf-8')
        report['checks'].append({'name':'report-path-unit','status':'PASS' if paths_tests.returncode==0 else 'FAILED','exit_code':paths_tests.returncode})
        if paths_tests.returncode:report['status']='FAILED';code=1;return code
        if not a.core_only:
            result,python=bp.gate(out/'browser-preflight',not a.offline,a.retry_browser)
            report['browser_preflight']=result
            if result['status']!='READY':
                report['reason']=result['reason'];report['browser']='HOLD';return code
            report['browser']='READY'
        else:python=Path(sys.executable)
        proc=subprocess.run([str(python),'-B','-X','utf8','scripts/verify_v3.py']+(['--quick'] if a.quick else []),
                            cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=1200)
        (out/'regression.log').write_text(proc.stdout,encoding='utf-8')
        inherited_path=report_path(ROOT,proc.stdout,'v3')
        inherited=json.loads(inherited_path.read_text(encoding='utf-8'))
        report['inherited_report']=inherited_path.relative_to(ROOT).as_posix()
        if 'inherited_report' in inherited:report['nested_report']=inherited['inherited_report']
        report['checks']+=inherited['checks']
        if proc.returncode:
            report['reason']=inherited.get('reason','inherited regression failed')
            report['status']='FAILED' if proc.returncode!=2 else 'HOLD';code=1 if report['status']=='FAILED' else 2;return code
        if a.core_only:
            report['status']='CORE_VERIFIED';report['browser']='NOT CLAIMED';code=0;return code
        # The earlier v3 runner permits a browser HOLD; the full release gate does not.
        needed={'v2/original-browser','v2/study-browser','v2/v2-browser','dashboard-browser'}
        passed={c['name'] for c in report['checks'] if c['status']=='PASS'}
        if not needed<=passed:
            report['reason']='BROWSER_REGRESSION_NOT_PASS';report['browser']='HOLD';return code
        public=subprocess.run([str(python),'-B','tests/v3_browser_verify.py','public/v3/index.html','--out',str(out/'public-browser')],cwd=ROOT,
                              capture_output=True,text=True,timeout=180)
        report['checks'].append({'name':'public-v3-browser','status':'PASS' if public.returncode==0 else 'HOLD' if public.returncode==2 else 'FAILED','exit_code':public.returncode})
        if public.returncode:
            code=public.returncode;report['status']='HOLD' if code==2 else 'FAILED';report['browser']=report['status'];return code
        report['status']='QUICK_VERIFIED' if a.quick else 'VERIFIED';report['browser']='PASS';code=0
    except Exception as e:
        report['status']='FAILED';report['reason']=type(e).__name__+': '+str(e);code=1
    finally:
        report['exit_code']=code
        (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(f'{report["status"]} | browser {report["browser"]} | exit {code} | {out.relative_to(ROOT).as_posix()}/verification.json')
    return code
if __name__=='__main__':sys.exit(main())
