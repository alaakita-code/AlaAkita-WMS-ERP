"""Local deterministic transaction sandbox. No real ERP connections."""
import argparse
import csv
import datetime as dt
import io
import json
import re
import sqlite3
import sys
from pathlib import Path
from contextlib import closing

HEADER = ('transaction_id','date','site','sku','direction','quantity')
IDENT = re.compile(r'[A-Z0-9_-]{1,40}')
def read_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f, strict=True))
    if not rows or tuple(rows[0]) != HEADER:
        raise ValueError('CSV 標頭錯誤')
    return [tuple(x.strip() for x in r) for r in rows[1:]]
def validate(r):
    if len(r)!=6: return False
    i,d,s,k,t,q=r
    if not all(IDENT.fullmatch(x) for x in (i,s,k)): return False
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',d): return False
    try:
        if dt.date.fromisoformat(d).year < 1900: return False
    except ValueError: return False
    return t in ('IN','OUT') and bool(re.fullmatch(r'[1-9][0-9]{0,5}',q))
def classify(current, history):
    known={}
    for r in history:
        if not validate(r) or r[0] in known: raise ValueError('歷史資料不合法或 ID 重複')
        known[r[0]]=r
    seen=dict(known)
    result=[]
    queue=[]
    for r in current:
        if not validate(r): status='INVALID'
        elif r[0] in seen:
            status=('HISTORY_DUPLICATE' if r[0] in known else 'BATCH_DUPLICATE') if seen[r[0]]==r else 'CONFLICT'
        else:
            status='READY'; seen[r[0]]=r; queue.append(r)
        result.append({'status':status,'row':r})
    hold=any(x['status'] in ('INVALID','CONFLICT') for x in result)
    return {'status':'HOLD' if hold else 'READY' if queue else 'EMPTY',
            'counts':{k:sum(x['status']==k for x in result) for k in ('READY','HISTORY_DUPLICATE','BATCH_DUPLICATE','INVALID','CONFLICT')},
            'queue':sorted(queue,key=lambda r:(r[1],r[0])),'results':result}
def run(db,current,history=None,commit=False):
    with closing(sqlite3.connect(db)) as con, con:
        con.execute('CREATE TABLE IF NOT EXISTS ledger (transaction_id TEXT PRIMARY KEY,date TEXT,site TEXT,sku TEXT,direction TEXT,quantity TEXT)')
        con.execute('BEGIN IMMEDIATE')
        old=con.execute('SELECT * FROM ledger').fetchall()
        if history is not None:
            # Seed only an empty ledger; no implicit overwrites.
            if old: raise ValueError('已有歷史資料，不得再次初始化')
            classify([],history)
            con.executemany('INSERT INTO ledger VALUES (?,?,?,?,?,?)',history)
            old=history
        res=classify(current,old)
        res['posted']=0
        if commit and res['status']=='READY':
            con.executemany('INSERT INTO ledger VALUES (?,?,?,?,?,?)',res['queue'])
            res['posted']=len(res['queue'])
        res['ledger_count']=len(old)+res['posted']
        return res
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',required=True);p.add_argument('--current',required=True)
    p.add_argument('--seed-history');p.add_argument('--queue');p.add_argument('--commit-mock',action='store_true')
    a=p.parse_args()
    try:
        # Queue output is an exclusively-created file: stale file is never overwritten.
        if a.queue and Path(a.queue).exists(): raise ValueError('佇列輸出已存在，請改用新檔名')
        if a.queue and a.commit_mock: raise ValueError('產生佇列和模擬寫入請分開執行')
        res=run(a.db,read_csv(a.current),read_csv(a.seed_history) if a.seed_history else None,a.commit_mock)
        if a.queue and res['status']=='READY':
            with open(a.queue,'x',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(HEADER);w.writerows(res['queue'])
        print(json.dumps(res,ensure_ascii=False,indent=2))
        return 2 if res['status']=='HOLD' else 0
    except (ValueError,OSError,csv.Error,sqlite3.Error) as e:
        print(json.dumps({'status':'HOLD','error':str(e)},ensure_ascii=False));return 2
if __name__=='__main__': sys.exit(main())
