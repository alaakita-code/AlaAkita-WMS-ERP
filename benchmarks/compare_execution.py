"""Controlled comparison of frozen v1.3.0 reference vs v2 local workflow."""
import argparse, datetime as dt, json, statistics, tempfile, sys, hashlib
from pathlib import Path
import benchmark as b
import reference_workflow as legacy
import workflow as current
from unittest.mock import patch

def run(out,sizes=b.SIZES,trials=3):
    out.mkdir(parents=True,exist_ok=False)
    report={'status':'HOLD','scope':'same synthetic input, local SQLite; no people, network or ERP timing',
            'environment':b.preflight(),'trials':trials,'baseline_sha256':b.hashfile(Path(legacy.__file__)),
            'candidate_sha256':b.hashfile(Path(current.__file__)),'samples':[],
            'human_baseline':'NOT RUN','production_erp':'HOLD','performance_gate':'OBSERVE'}
    code=2
    try:
        if report['environment']['status']!='READY':return code
        for n in sizes:
            h,c,labels,q=b.fixture(n);folder=out/f'fixture-{n}';folder.mkdir()
            b.write_csv(folder/'history.csv',h);b.write_csv(folder/'source.csv',c)
            results={k:[] for k in ('before','after')}
            for i in range(trials):
                for key in (('before','after') if i%2==0 else ('after','before')):
                    with patch.object(b,'workflow',legacy if key=='before' else current):
                        r=b.run_workflow(n,folder,h,c,q)
                    results[key].append(r)
            med={k:statistics.median(x['execute']['wall_seconds'] for x in v) for k,v in results.items()}
            sample={'source_rows':n,'history_rows':len(h),'new_rows':len(q),'input_sha256':{f:b.hashfile(folder/f) for f in ('history.csv','source.csv')},
                    'results':results,'median_execute_seconds':med,'elapsed_ratio':med['before']/med['after'],
                    'status':'PASS'}
            report['samples'].append(sample)
            print(f"{n} rows: {med['before']:.4f}s → {med['after']:.4f}s (median), oracle PASS",flush=True)
        report['status']='PASS';code=0
    except KeyboardInterrupt:report['reason']='interrupted'
    except Exception as e:report['status']='FAILED';report['reason']=type(e).__name__+': '+str(e);code=1
    finally:
        report['exit_code']=code
        (out/'comparison.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(f"{report['status']} | exit {code} | {out.relative_to(b.ROOT)}/comparison.json",flush=True)
    return code
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');a=p.parse_args()
    sys.exit(run(b.ROOT/'reports'/('compare-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f')),(10,100) if a.quick else b.SIZES))
