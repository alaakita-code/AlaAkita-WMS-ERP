"""Local operator workflow: review decisions are explicit, not identity authentication."""
import argparse, json, sys, sqlite3
from pathlib import Path
import workflow as w

def label(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(x)<32 for x in value):
        raise ValueError('覆核標籤或原因格式不符')
    return value.strip()

def queue(db):
    """Read actionable state; no submission and no external notification."""
    with w.tx(db) as c:
        records=[]
        for r in c.execute("SELECT id,status,source_sha256,approval_sha256,counts,error FROM batches ORDER BY created_at,id"):
            events=[x[0] for x in c.execute("SELECT event FROM audit WHERE batch_id=? ORDER BY seq",(r['id'],))]
            action={'READY':'REVIEW','HOLD':'ACKNOWLEDGE' if 'REVIEW_ACK' not in events else 'INVESTIGATE',
                    'PAUSED':'REVIEW_RESUME','APPROVED':'EXECUTE_EXPLICITLY'}.get(r['status'])
            if action:records.append({'batch':r['id'],'status':r['status'],'source_sha256':r['source_sha256'],
                'approval_sha256':r['approval_sha256'],'counts':json.loads(r['counts']),'action':action,'reason':r['error']})
        return {'status':'REVIEW_REQUIRED' if records else 'CLEAR','enabled':w.enabled(c),'items':records,
                'scope':'local notice only; not email or authenticated authorization'}

def decide(db,b,digest,action,reviewer,reason):
    reviewer=label(reviewer,80);reason=label(reason,300)
    with w.tx(db) as c:
        r=w.batch(c,b)
        if r['approval_sha256']!=digest:raise ValueError('核准雜湊不同')
        if action=='approve':
            if not w.enabled(c) or r['status']!='READY':raise ValueError('未達核准條件')
            w.check_integrity(r)
            c.execute("UPDATE batches SET status='APPROVED',approved_at=? WHERE id=?",(w.now(),b))
            w.audit(c,b,'APPROVE',approval_sha256=digest,reviewer=reviewer,reason=reason)
        elif action=='reject':
            if r['status']!='READY':raise ValueError('僅可退回 READY 批次')
            c.execute("UPDATE batches SET status='HOLD',error=? WHERE id=?",('人工退回：'+reason,b))
            w.audit(c,b,'REVIEW_REJECT',approval_sha256=digest,reviewer=reviewer,reason=reason)
        elif action=='acknowledge':
            if r['status']!='HOLD':raise ValueError('僅可確認 HOLD')
            # Confirmation is not authorization. Repeated acknowledgements are rejected.
            if c.execute("SELECT 1 FROM audit WHERE batch_id=? AND event='REVIEW_ACK'",(b,)).fetchone():
                raise ValueError('此 HOLD 已有確認紀錄')
            w.audit(c,b,'REVIEW_ACK',approval_sha256=digest,reviewer=reviewer,reason=reason)
        elif action=='resume':
            if r['status']!='PAUSED' or not w.enabled(c):raise ValueError('未達恢復條件')
            try:w.validated_snapshot(c,r)
            except (ValueError,w.csv.Error) as e:
                return w.pause(c,b,'HOLD',str(e),0)
            c.execute("UPDATE batches SET status='APPROVED',error=NULL WHERE id=?",(b,))
            w.audit(c,b,'REVIEW_RESUME',approval_sha256=digest,reviewer=reviewer,reason=reason)
        else:raise ValueError('未知覆核動作')
        return w.summary(c,b)

def run(db,b,fail_after=None,*,max_seconds=None,after_commit=None):
    with w.tx(db) as c:
        r=w.batch(c,b)
        if r['status'] not in ('APPROVED','COMPLETED'):raise ValueError('須先核准或恢復覆核')
    return w.execute(db,b,fail_after,allow_paused=False,max_seconds=max_seconds,after_commit=after_commit)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True)
    subs=p.add_subparsers(dest='cmd',required=True)
    subs.add_parser('queue')
    for name in ('approve','reject','acknowledge','resume'):
        s=subs.add_parser(name);s.add_argument('batch');s.add_argument('digest');s.add_argument('--reviewer',required=True);s.add_argument('--reason',required=True)
    r=subs.add_parser('execute');r.add_argument('batch');r.add_argument('--fail-after',type=int)
    args=p.parse_args()
    try:
        if args.cmd=='queue':out=queue(args.db)
        elif args.cmd=='execute':out=run(args.db,args.batch,args.fail_after)
        else:out=decide(args.db,args.batch,args.digest,args.cmd,args.reviewer,args.reason)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return 2 if out['status'] in ('REVIEW_REQUIRED','HOLD','PAUSED') else 0
    except (ValueError,OSError,sqlite3.Error) as e:
        print(json.dumps({'status':'HOLD','reason':str(e)},ensure_ascii=False));return 2
if __name__=='__main__':sys.exit(main())
