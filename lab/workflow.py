"""Phase 5 local simulation orchestrator (Python standard library only)."""
import argparse,csv,datetime as dt,hashlib,io,json,sqlite3,sys,time,zipfile
from pathlib import Path
from contextlib import contextmanager
from pipeline import HEADER,classify,validate,read_csv

def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def dump(o): return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def sha(b): return hashlib.sha256(b).hexdigest()
def parse(raw):
    if len(raw)>2*1024*1024: raise ValueError('來源超過 2 MB')
    rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
    if not rows or tuple(rows[0])!=HEADER: raise ValueError('CSV 標頭錯誤')
    if len(rows)>10001: raise ValueError('來源超過 10,000 筆')
    return [tuple(x.strip() for x in r) for r in rows[1:]]
def csv_bytes(rows):
    s=io.StringIO(newline='');w=csv.writer(s);w.writerow(HEADER);w.writerows(rows)
    return s.getvalue().encode('utf-8-sig')
def approval_digest(source_hash,queue): return sha(dump({'source_sha256':source_hash,'queue':queue}).encode())
SCHEMA='''
CREATE TABLE IF NOT EXISTS ledger (transaction_id TEXT PRIMARY KEY,date TEXT,site TEXT,sku TEXT,direction TEXT,quantity TEXT);
CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY,source_sha256 TEXT UNIQUE NOT NULL,source_name TEXT NOT NULL,raw BLOB NOT NULL,status TEXT NOT NULL,queue TEXT NOT NULL,counts TEXT NOT NULL,approval_sha256 TEXT NOT NULL,created_at TEXT NOT NULL,approved_at TEXT,elapsed REAL NOT NULL DEFAULT 0,error TEXT);
CREATE TABLE IF NOT EXISTS checkpoints(batch_id TEXT NOT NULL,transaction_id TEXT NOT NULL,result TEXT NOT NULL,at TEXT NOT NULL,PRIMARY KEY(batch_id,transaction_id),FOREIGN KEY(batch_id) REFERENCES batches(id));
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,at TEXT NOT NULL,batch_id TEXT,event TEXT NOT NULL,details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
INSERT OR IGNORE INTO settings VALUES('enabled','1');
'''
@contextmanager
def tx(db):
    con=sqlite3.connect(db,timeout=10)
    con.row_factory=sqlite3.Row
    try:
        con.execute('PRAGMA foreign_keys=ON')
        con.executescript(SCHEMA)
        con.execute('BEGIN IMMEDIATE')
        yield con
        con.commit()
    except BaseException:
        con.rollback();raise
    finally: con.close()
def audit(c,b,event,**details):
    c.execute('INSERT INTO audit(at,batch_id,event,details) VALUES(?,?,?,?)',(now(),b,event,dump(details)))
def ledger(c): return [tuple(r) for r in c.execute('SELECT * FROM ledger ORDER BY date,transaction_id')]
def enabled(c): return c.execute("SELECT value FROM settings WHERE key='enabled'").fetchone()[0]=='1'
def batch(c,b):
    r=c.execute('SELECT * FROM batches WHERE id=?',(b,)).fetchone()
    if r is None: raise ValueError('找不到批次')
    return r
def summary(c,b):
    r=batch(c,b)
    checkpoint=[dict(x) for x in c.execute('SELECT transaction_id,result,at FROM checkpoints WHERE batch_id=? ORDER BY transaction_id',(b,))]
    return {**{k:r[k] for k in ('id','source_name','source_sha256','status','approval_sha256','created_at','approved_at','elapsed','error')},'counts':json.loads(r['counts']),'queue':json.loads(r['queue']),'checkpoints':checkpoint,'posted':sum(x['result']=='POSTED' for x in checkpoint),'ledger_count':len(ledger(c))}
def init(db,history):
    raw=Path(history).read_bytes(); rows=parse(raw);classify([],rows)
    with tx(db) as c:
        if ledger(c) or c.execute('SELECT count(*) FROM batches').fetchone()[0] or c.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone(): raise ValueError('已有歷史或批次，不可重新初始化')
        c.executemany('INSERT INTO ledger VALUES(?,?,?,?,?,?)',rows)
        c.execute("INSERT INTO settings VALUES('initialized','1')")
        audit(c,None,'INIT',count=len(rows),sha256=sha(raw))
        return {'status':'INITIALIZED','ledger_count':len(rows)}
def prepare(db,path):
    path=Path(path)
    # Read once; same bytes used for hash and parse.
    with path.open('rb') as f: raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024: raise ValueError('來源超過 2 MB')
    digest=sha(raw); b='B-'+digest
    with tx(db) as c:
        if not enabled(c): raise ValueError('流程已停用')
        if not c.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone(): raise ValueError('請先初始化歷史帳本')
        if c.execute('SELECT 1 FROM batches WHERE id=?',(b,)).fetchone():
            audit(c,b,'DUPLICATE_SCAN',source=path.name)
            return summary(c,b)
        err=None
        try:
            r=classify(parse(raw),ledger(c)); status=r['status']; q=r['queue'] if status=='READY' else []; counts=r['counts']
            if status=='HOLD':err='交易衝突或非法資料'
        except (ValueError,csv.Error) as e:
            status='HOLD';q=[];counts={};err=str(e)
        c.execute('INSERT INTO batches(id,source_sha256,source_name,raw,status,queue,counts,approval_sha256,created_at,error) VALUES(?,?,?,?,?,?,?,?,?,?)',(b,digest,path.name,raw,status,dump(q),dump(counts),approval_digest(digest,q),now(),err))
        audit(c,b,'PREPARE',status=status,counts=counts,error=err)
        return summary(c,b)
def check_integrity(r):
    q=json.loads(r['queue'])
    if sha(r['raw'])!=r['source_sha256'] or approval_digest(r['source_sha256'],q)!=r['approval_sha256']: raise ValueError('來源或核准佇列雜湊不符')
    source=parse(r['raw']); source_set=set(source)
    if any(not validate(x) or tuple(x) not in source_set for x in q) or len({x[0] for x in q})!=len(q): raise ValueError('佇列與來源不一致')
    return [tuple(x) for x in q],source
def approve(db,b,digest):
    with tx(db) as c:
        r=batch(c,b)
        if not enabled(c) or r['status']!='READY' or r['approval_sha256']!=digest: raise ValueError('未達核准條件或雜湊不同')
        check_integrity(r)
        c.execute("UPDATE batches SET status='APPROVED',approved_at=? WHERE id=?",(now(),b))
        audit(c,b,'APPROVE',approval_sha256=digest)
        return summary(c,b)
def pause(c,b,status,error,elapsed):
    c.execute('UPDATE batches SET status=?,error=?,elapsed=elapsed+? WHERE id=?',(status,error,elapsed,b))
    audit(c,b,status,error=error)
    return summary(c,b)
@contextmanager
def row_transaction(c):
    """One independently committed row; never hold a lock across rows."""
    c.execute('BEGIN IMMEDIATE')
    try:
        yield
        c.commit()
    except BaseException:
        c.rollback()
        raise

def validated_snapshot(c,r):
    q,source=check_integrity(r)
    old=ledger(c);known={x[0]:x for x in old};qmap={x[0]:x for x in q}
    if classify(source,old)['status']=='HOLD': raise ValueError('重新核對出現衝突或非法資料')
    if any(x[0] not in qmap and known.get(x[0])!=x for x in source): raise ValueError('歷史帳本與核准基準不一致')
    done={x[0] for x in c.execute('SELECT transaction_id FROM checkpoints WHERE batch_id=?',(r['id'],))}
    if any(x not in qmap or known.get(x)!=qmap[x] for x in done): raise ValueError('checkpoint 與帳本不一致')
    return known,[x for x in q if x[0] not in done]

def execute(db,b,fail_after=None,*,allow_paused=True,max_seconds=None,after_commit=None):
    if fail_after is not None and fail_after<1: raise ValueError('故障注入筆數須大於 0')
    if max_seconds is not None and not (0<max_seconds<=3600):raise ValueError('執行時間預算不合法')
    start=time.perf_counter();processed=0
    c=sqlite3.connect(db,timeout=10);c.row_factory=sqlite3.Row
    snapshot=None;version=None;cacheable=False
    try:
        c.execute('PRAGMA foreign_keys=ON');c.executescript(SCHEMA)
        while True:
            with row_transaction(c):
                r=batch(c,b)
                if r['status'] not in ('APPROVED','PAUSED','COMPLETED') or (r['status']=='PAUSED' and not allow_paused):
                    raise ValueError('批次未核准、尚未恢復覆核或已 HOLD')
                if r['status']=='COMPLETED': return summary(c,b)
                if not enabled(c): return pause(c,b,'PAUSED','流程已停用',time.perf_counter()-start)
                # Same connection only, sampled under the write reservation.
                # External commits invalidate the entire snapshot. Triggers can cause
                # untracked own writes, so any trigger disables reuse.
                marker=c.execute('PRAGMA main.data_version').fetchone()
                current_version=marker[0] if marker is not None else None
                if snapshot is None or not cacheable or current_version!=version:
                    try:
                        known,pending=validated_snapshot(c,r)
                    except (ValueError,csv.Error) as e:
                        return pause(c,b,'HOLD',str(e),time.perf_counter()-start)
                    from collections import deque
                    snapshot=(known,deque(pending))
                    cacheable=current_version is not None and not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' LIMIT 1").fetchone()
                    version=current_version
                known,pending=snapshot
                if not pending: return pause(c,b,'COMPLETED',None,time.perf_counter()-start)
                if max_seconds is not None and time.perf_counter()-start>=max_seconds:
                    return pause(c,b,'PAUSED','已達執行時間預算，等待人工恢復',time.perf_counter()-start)
                if fail_after is not None and processed>=fail_after:
                    return pause(c,b,'PAUSED','模擬中斷：等待人工恢復',time.perf_counter()-start)
                item=pending[0]
                if item[0] in known: result='ALREADY_PRESENT'
                else:
                    c.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',item);result='POSTED'
                c.execute('INSERT INTO checkpoints VALUES(?,?,?,?)',(b,item[0],result,now()))
                audit(c,b,'CHECKPOINT',transaction_id=item[0],result=result)
            # Update the cache only after successful commit. Failed commits exit.
            known[item[0]]=item;pending.popleft();processed+=1
            if after_commit is not None:after_commit(processed)
    finally:
        c.close()
def control(db,on):
    with tx(db) as c:
        c.execute("UPDATE settings SET value=? WHERE key='enabled'",('1' if on else '0',));audit(c,None,'ENABLE' if on else 'STOP')
        return {'status':'ENABLED' if on else 'STOPPED'}
def status(db,manual_seconds=30):
    if not 0<=manual_seconds<=3600: raise ValueError('人工基準秒數需 0–3600')
    with tx(db) as c:
        batches=[summary(c,r[0]) for r in c.execute('SELECT id FROM batches ORDER BY created_at')]
        posted=sum(b['posted'] for b in batches);elapsed=sum(b['elapsed'] for b in batches)
        return {'enabled':enabled(c),'ledger_count':len(ledger(c)),'batches':batches,'metrics':{'posted':posted,'elapsed_seconds':round(elapsed,6),'manual_baseline_seconds_per_row':manual_seconds,'estimated_manual_seconds':posted*manual_seconds,'estimated_difference_seconds':round(posted*manual_seconds-elapsed,6),'note':'不含人工覆核、等待及 UI 操作；非實際節省工時'}}
def scan(db,inbox,notice):
    results=[];folder=Path(inbox)
    if not folder.is_dir(): raise ValueError('inbox 不存在')
    for p in sorted(folder.glob('*.csv')):
        try:
            r=prepare(db,p);results.append({'file':p.name,'status':r['status'],'id':r['id'],'error':r['error']})
        except (ValueError,OSError,sqlite3.Error) as e: results.append({'file':p.name,'status':'HOLD','error':str(e)})
    report={'at':now(),'mode':'PREPARE_ONLY','status':'HOLD' if any(x['status']=='HOLD' for x in results) else 'OK','files':results}
    with Path(notice).open('a',encoding='utf-8') as f:f.write(dump(report)+'\n')
    return report
def evidence(db,out):
    with tx(db) as c:
        batches=[summary(c,r[0]) for r in c.execute('SELECT id FROM batches ORDER BY created_at')]
        entries={'ledger.csv':csv_bytes(ledger(c)),'audit.json':dump([{**dict(r),'details':json.loads(r['details'])} for r in c.execute('SELECT * FROM audit ORDER BY seq')]).encode(),'batches.json':dump(batches).encode()}
        for r in c.execute('SELECT id,raw FROM batches'):entries['sources/'+r['id']+'.csv']=r['raw']
    entries['manifest.json']=dump({'version':'1.1.0','created_at':now(),'files':{k:sha(v) for k,v in entries.items()}}).encode()
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in entries.items(): z.writestr(k,v)
    return verify_evidence(out)
def verify_evidence(path):
    with zipfile.ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())): raise ValueError('重複檔名')
        m=json.loads(z.read('manifest.json'));expected=m['files']
        if set(z.namelist())!=set(expected)|{'manifest.json'}: raise ValueError('檔案清單不符')
        for k,v in expected.items():
            if sha(z.read(k))!=v: raise ValueError('雜湊不符: '+k)
        # Verify checkpoint and source association independently from manifest.
        old=parse(z.read('ledger.csv'));classify([],old);known={x[0]:x for x in old}
        bs=json.loads(z.read('batches.json'));logs=json.loads(z.read('audit.json'))
        for b in bs:
            raw=z.read('sources/'+b['id']+'.csv')
            if sha(raw)!=b['source_sha256'] or approval_digest(b['source_sha256'],b['queue'])!=b['approval_sha256']:raise ValueError('來源核准雜湊不符')
            q={r[0]:tuple(r) for r in b['queue']}
            for cp in b['checkpoints']:
                i=cp['transaction_id']
                if i not in q or known.get(i)!=q[i] or not any(x['batch_id']==b['id'] and x['event']=='CHECKPOINT' and x['details']=={'transaction_id':i,'result':cp['result']} for x in logs):raise ValueError('checkpoint 與帳本/稽核不一致')
            if b['status']=='COMPLETED' and set(q)!={x['transaction_id'] for x in b['checkpoints']}:raise ValueError('完成批次仍缺 checkpoint')
        return {'status':'VERIFIED','files':len(expected),'ledger_count':len(old),'batches':len(bs),'checkpoints':sum(len(b['checkpoints']) for b in bs)}
def verify_web(path):
    obj=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    payload=obj['payload']; digest=obj['sha256']
    if not isinstance(payload,str): raise ValueError('證據格式錯誤')
    if digest is not None and sha(payload.encode('utf-8'))!=digest: raise ValueError('證據雜湊不符')
    snap=json.loads(payload);rows=parse(snap['ledger_csv'].encode('utf-8'));classify([],rows)
    if len(rows)!=snap['ledger_count']: raise ValueError('帳本筆數不符')
    ids={r[0] for r in rows};posted=set()
    for a in snap['audit']:
        if a['event']=='清除模擬帳本': posted.clear()
        elif a['event']=='模擬入帳':
            d=a['details']
            if len(set(d['ids']))!=d['count'] or posted.intersection(d['ids']): raise ValueError('稽核有重複交易')
            posted.update(d['ids'])
    if not posted.issubset(ids): raise ValueError('已入帳交易不在歷史帳本')
    return {'status':'VERIFIED' if digest else 'HOLD','ledger_count':len(rows),'audited_posted':len(posted),'sha256_verified':bool(digest),'note':'未提供 SHA-256 時僅完成內容檢查' if not digest else '雜湊完整性與交易 ID 驗證，非電子簽章'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--db',default='workflow.db');s=p.add_subparsers(dest='cmd',required=True)
    for name,args in [('init',['history']),('prepare',['source']),('approve',['batch','sha256']),('execute',['batch']),('status',[]),('stop',[]),('enable',[]),('scan',['inbox','notice']),('evidence',['output']),('verify',['output']),('verify-web',['output'])]:
        q=s.add_parser(name)
        for a in args:q.add_argument(a)
        if name=='execute':q.add_argument('--fail-after',type=int)
        if name=='status':q.add_argument('--manual-seconds',type=float,default=30)
    a=p.parse_args()
    try:
        f={'init':lambda:init(a.db,a.history),'prepare':lambda:prepare(a.db,a.source),'approve':lambda:approve(a.db,a.batch,a.sha256),'execute':lambda:execute(a.db,a.batch,a.fail_after),'status':lambda:status(a.db,a.manual_seconds),'stop':lambda:control(a.db,False),'enable':lambda:control(a.db,True),'scan':lambda:scan(a.db,a.inbox,a.notice),'evidence':lambda:evidence(a.db,a.output),'verify':lambda:verify_evidence(a.output),'verify-web':lambda:verify_web(a.output)}[a.cmd]
        r=f();print(json.dumps(r,ensure_ascii=False,indent=2))
        return 2 if r.get('status') in ('HOLD','PAUSED') else 0
    except (ValueError,OSError,csv.Error,sqlite3.Error,zipfile.BadZipFile,KeyError,TypeError) as e:
        print(json.dumps({'status':'HOLD','error':str(e)},ensure_ascii=False));return 2
if __name__=='__main__':sys.exit(main())
