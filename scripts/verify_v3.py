"""Full local quality gate: inherited regression, mutation, recovery and generated report."""
import argparse,datetime as dt,json,re,subprocess,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'lab'));sys.path.insert(0,str(ROOT/'benchmarks'))
import planning, job, dashboard_v3
from report_paths import report_path
def main():
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');a=p.parse_args()
    out=ROOT/'reports'/('verify-v3-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'));out.mkdir(parents=True)
    report={'version':'3.0.0','mode':'QUICK' if a.quick else 'FULL','status':'HOLD','checks':[],
            'production_erp':'HOLD','human_time':'NOT RUN','physical_device_failure':'NOT RUN','environment':planning.resources(ROOT,128*1024**2),
            'browser':'NOT RUN'}
    code=2;py=[sys.executable,'-B','-X','utf8']
    def run(name,args,optional=False,defer_failure=False):
        r=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=300)
        (out/(name+'.log')).write_text(r.stdout,encoding='utf-8')
        state='PASS' if r.returncode==0 else 'HOLD' if optional and r.returncode==2 else 'FAILED'
        report['checks'].append({'name':name,'status':state,'exit_code':r.returncode})
        print(f'{name}: {state}',flush=True)
        if state=='FAILED' and not defer_failure:raise RuntimeError(name)
        return r.stdout,state
    try:
        if report['environment']['status']!='READY' or not shutil.which('node'):
            report['reason']='Python、Node 或資源門禁不足；不安裝、不執行重負載';return code
        text,state=run('inherited-regression-and-benchmark',py+['scripts/verify_v2.py']+(['--quick'] if a.quick else []),defer_failure=True)
        inherited_path=report_path(ROOT,text,'v2')
        inherited=job.load(inherited_path)
        report['inherited']=inherited
        report['inherited_report']=inherited_path.relative_to(ROOT).as_posix()
        report['checks'] += [dict(x,name='v2/'+x['name']) for x in inherited['checks']]
        if state!='PASS':
            report['reason']=inherited.get('reason','inherited regression failed')
            report['status']='FAILED';code=1;return code
        comparison=job.load(inherited_path.parent/'comparison/comparison.json')
        run('mutation',py+['benchmarks/mutation_v3.py','--out',str(out/'mutation')])
        run('recovery',py+['benchmarks/recovery_checks.py','--out',str(out/'recovery')])
        run('beginner-demo',py+['lab/demo_v3.py','--out',str(out/'demo')])
        mutation=job.load(out/'mutation/mutation.json');recovery=job.load(out/'recovery/recovery.json');demo=job.load(out/'demo/demo.json')
        job.json_atomic(out/'comparison.json',comparison)
        report['status']='QUICK_VERIFIED_LOCAL' if a.quick else 'VERIFIED_LOCAL'
        page=out/'dashboard.html';job.atomic(page,dashboard_v3.render(report,comparison,mutation,recovery,demo).encode())
        run('dashboard-structure',py+['tests/dashboard_check.py',str(page),str(out/'recovery/recovery.json'),str(out/'mutation/mutation.json'),str(out/'comparison.json')])
        _,browser=run('dashboard-browser',py+['tests/v3_browser_verify.py',str(page),'--out',str(out/'browser')],optional=True)
        report['browser']=browser
        code=0
    except KeyboardInterrupt:report['status']='HOLD';report['reason']='interrupted';code=2
    except Exception as e:report['status']='FAILED';report['reason']=type(e).__name__+': '+str(e);code=1
    finally:
        report['exit_code']=code;job.json_atomic(out/'verification.json',report)
        print(f'{report["status"]} | browser {report["browser"]} | exit {code} | {out.relative_to(ROOT).as_posix()}/verification.json')
    return code
if __name__=='__main__':sys.exit(main())
