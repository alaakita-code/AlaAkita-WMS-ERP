"""End-to-end synthetic operator demo. All decisions are scripted test inputs."""
import argparse,datetime as dt,json,sys,tempfile
from pathlib import Path
import workflow as w,review,metrics
from pipeline import read_csv
ROOT=Path(__file__).resolve().parent
def run(out):
    out.mkdir(parents=True,exist_ok=False)
    records=[]
    def check(id,ok):
        if not ok:raise AssertionError(id)
        records.append({'case':id,'status':'PASS'})
    with tempfile.TemporaryDirectory(prefix='wms-v2-') as tmp:
        db=Path(tmp)/'lab.db'
        w.init(db,ROOT/'data/history.csv')
        b=w.prepare(db,ROOT/'data/current.csv');i=b['id'];d=b['approval_sha256']
        check('PREPARE_REVIEW',review.queue(db)['items'][0]['action']=='REVIEW')
        try:review.run(db,i)
        except ValueError:check('UNAPPROVED_BLOCKED',w.status(db)['ledger_count']==2)
        else:raise AssertionError('UNAPPROVED_BLOCKED')
        def decision(action,b,reason):
            return review.decide(db,b['id'],b['approval_sha256'],action,'SIMULATED_REVIEWER',reason)
        check('APPROVE_WITHOUT_POST',decision('approve',b,'synthetic oracle approved')['status']=='APPROVED' and w.status(db)['ledger_count']==2)
        check('INTERRUPT',review.run(db,i,1)['status']=='PAUSED')
        check('RESUME_NOTICE',review.queue(db)['items'][0]['action']=='REVIEW_RESUME')
        w.control(db,False)
        try:decision('resume',b,'synthetic stopped')
        except ValueError:check('STOP_BLOCKS_RESUME',w.status(db)['ledger_count']==3)
        else:raise AssertionError('STOP_BLOCKS_RESUME')
        w.control(db,True)
        check('REVIEW_RESUME',decision('resume',b,'synthetic reconciliation')['status']=='APPROVED')
        e=review.run(db,i);check('COMPLETE',e['status']=='COMPLETED' and e['posted']==3)
        with w.tx(db) as c:check('LEDGER_ORACLE',w.ledger(c)==read_csv(ROOT/'tests/fixtures/accepted-history.csv'))
        check('REPLAY',review.run(db,i)['posted']==3 and w.status(db)['ledger_count']==5)
        conflict=w.prepare(db,ROOT/'data/conflict.csv')
        check('CONFLICT_HOLD',conflict['status']=='HOLD')
        check('ACK_STILL_HOLD',decision('acknowledge',conflict,'synthetic exception confirmed')['status']=='HOLD')
        p=Path(tmp)/'reject.csv';p.write_bytes(w.csv_bytes([('TX-999','2026-12-01','TPE-001','ANT-01','IN','1')]))
        r=w.prepare(db,p);check('REJECT_HOLD',decision('reject',r,'synthetic reject')['status']=='HOLD')
        pack=out/'synthetic-proof.zip';check('EVIDENCE_VERIFY',w.evidence(db,pack)['status']=='VERIFIED')
        final=review.queue(db)
        check('EXCEPTION_QUEUE_AND_LEDGER',len(final['items'])==2 and all(x['status']=='HOLD' for x in final['items']) and w.status(db)['ledger_count']==5)
        time_study=metrics.summarize(ROOT/'data/time-study-template.csv')
        check('NO_FABRICATED_HUMAN_TIME',time_study['status']=='NOT RUN')
        result={'status':'PASS','scope':'synthetic local E2E; scripted decisions, not human authorization','cases':records,
                'ledger_count':5,'new_transactions':3,'exceptions':2,'time_study':time_study,
                'notice_actions':[{'status':r['status'],'action':r['action']} for r in final['items']]}
        (out/'demo.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(f"PASS | {len(records)}/{len(records)} demo checks")
        return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=None);a=p.parse_args()
    target=a.out or ROOT/'reports'/('demo-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    try:run(target)
    except (ValueError,AssertionError,OSError) as e:
        print(f'FAILED | {type(e).__name__}: {e}');sys.exit(1)
