"""Managed local job: durable inputs, safe stop/recovery, atomic ZIP publication."""
import argparse, contextlib, hashlib, json, os, shutil, sqlite3, sys, tempfile, uuid, zipfile
from pathlib import Path
import workflow as w, review, planning

MANIFEST='job.json'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sync_dir(p):
    if os.name!='nt':
        fd=os.open(p,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
def atomic(path,data):
    path=Path(path)
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.part')
    with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path);sync_dir(path.parent)
def json_atomic(path,data):atomic(path,(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))
@contextlib.contextmanager
def lock(folder):
    """OS file lock released by process exit; all managed write commands use it."""
    folder=Path(folder);p=folder/'job.lock'
    if not folder.is_dir() or folder.is_symlink() or p.is_symlink():raise ValueError('工作資料夾不合法')
    with p.open('a+b') as f:
        if os.name=='nt':
            import msvcrt
            if f.tell()==0:f.write(b'0');f.flush()
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise ValueError('另一個工作程序正在執行')
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            try:fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise ValueError('另一個工作程序正在執行')
            try:yield
            finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)
def read_only(db):
    return sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=3)
def inspect(folder,verify_db=True):
    folder=Path(folder);m=load(folder/MANIFEST)
    if m['scope']!='isolated_local_mock' or m['version']!=3:raise ValueError('工作版本或範圍不符')
    for name,key in [('source.csv','source_sha256'),('history.csv','history_sha256')]:
        p=folder/name
        if p.is_symlink() or not p.is_file() or digest(p)!=m[key]:raise ValueError('封存輸入不符，勿覆寫或重送')
    db=folder/'job.db'
    if db.is_symlink() or not db.is_file():raise ValueError('帳本遺失，請由備份還原至新資料夾')
    with contextlib.closing(read_only(db)) as c:
        if verify_db and c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('帳本完整性檢查失敗')
        c.row_factory=sqlite3.Row;r=w.batch(c,m['batch'])
        if r['source_sha256']!=m['source_sha256'] or r['approval_sha256']!=m['approval_sha256']:raise ValueError('帳本與工作清單不符')
        if c.execute('SELECT count(*) FROM batches').fetchone()[0]!=1:raise ValueError('帳本超出單一工作範圍')
        if r['status'] in ('READY','APPROVED','PAUSED','COMPLETED','EMPTY'):
            w.validated_snapshot(c,r)
        q=w.summary(c,m['batch'])
    return m,q
def create(folder,history,source,budget=120):
    folder=Path(folder)
    if folder.exists() or folder.is_symlink():raise ValueError('工作資料夾已存在，禁止覆寫')
    plan,h,s=planning.evaluate(history,source,folder.parent,budget)
    if plan['status']!='READY':return plan
    folder.mkdir()
    with lock(folder):
        atomic(folder/'history.csv',h);atomic(folder/'source.csv',s)
        db=folder/'job.db';w.init(db,folder/'history.csv');b=w.prepare(db,folder/'source.csv')
        m={'version':3,'scope':'isolated_local_mock','batch':b['id'],'source_sha256':plan['source_sha256'],
           'history_sha256':plan['history_sha256'],'approval_sha256':b['approval_sha256'],'plan':plan,'reconcile_required':False}
        json_atomic(folder/MANIFEST,m)
        return state(folder)
def state(folder):
    folder=Path(folder);m,b=inspect(folder)
    interrupted=(folder/'executing.json').exists()
    completed=b['status'] in ('COMPLETED','EMPTY')
    result=folder/'result.zip'
    if result.exists():
        if not completed:raise ValueError('非完成批次卻已有輸出')
        check_result(folder)
    return {'status':'HOLD_RECONCILE' if m['reconcile_required'] else 'RECOVERY_REQUIRED' if interrupted else b['status'],
            'batch_status':b['status'],'planned':len(b['queue']),'committed':len(b['checkpoints']),
            'pending':len(b['queue'])-len(b['checkpoints']),'posted':b['posted'],
            'result':'VERIFIED' if result.exists() else 'PENDING_EXPORT' if completed else 'NOT_READY',
            'partial_files':sum(1 for p in folder.glob('*.part') if p.is_file()),
            'plan':m['plan']}
def guard(folder):
    if (folder/'backup-only').exists():raise ValueError('備份僅供還原，不得直接執行')
    m,b=inspect(folder)
    if m['reconcile_required']:raise ValueError('還原工作需先核對備份範圍，不得直接續跑')
    if (folder/'executing.json').exists():raise ValueError('上次執行未正常結束，請先 recover')
    return m,b
def decision(folder,action,reviewer,reason):
    folder=Path(folder)
    with lock(folder):
        m,b=guard(folder)
        review.decide(folder/'job.db',m['batch'],m['approval_sha256'],action,reviewer,reason)
        return state(folder)
def check_result(folder):
    path=folder/'result.zip'
    if path.is_symlink():raise ValueError('輸出不可為連結')
    w.verify_evidence(path)
    with contextlib.closing(read_only(folder/'job.db')) as c,zipfile.ZipFile(path) as z:
        c.row_factory=sqlite3.Row
        # Compare exact ledger, checkpoint, and audit contents; manifest alone is not authority.
        if z.read('ledger.csv')!=w.csv_bytes(w.ledger(c)):raise ValueError('既有輸出與帳本不符')
        b=load(folder/MANIFEST)['batch']
        if json.loads(z.read('batches.json'))!=[w.summary(c,b)]:raise ValueError('既有輸出與批次不符')
        logs=[{**dict(r),'details':json.loads(r['details'])} for r in c.execute('SELECT * FROM audit ORDER BY seq')]
        if json.loads(z.read('audit.json'))!=logs:raise ValueError('既有輸出與稽核不符')
def publish(folder):
    m,b=inspect(folder)
    if b['status'] not in ('COMPLETED','EMPTY'):raise ValueError('未完成，不產出正式結果')
    target=folder/'result.zip'
    if not target.exists():
        part=folder/('result-'+uuid.uuid4().hex+'.part')
        w.evidence(folder/'job.db',part)
        with part.open('rb+') as f:os.fsync(f.fileno())
        # Under the managed lock; never overwrite an existing final artifact.
        if target.exists():raise ValueError('輸出已存在，請查核')
        os.replace(part,target);sync_dir(folder)
    check_result(folder)
def backup_forecast(folder,root,every,pending):
    # Allow for a full growing DB, file copies and overhead, with 64 MiB reserve.
    count=2+pending//every
    per=2*(sum((folder/n).stat().st_size for n in ('source.csv','history.csv',MANIFEST,'job.db'))+1024**2)
    required=64*1024**2+count*per
    if planning.resources(root,required)['status']!='READY':raise ValueError('自動備份預估空間不足，請調整間隔或備份位置')
    return {'estimated_snapshots':count,'required_disk_bytes':required}
def configure_backup(folder,root,every=100):
    folder,root=Path(folder),Path(root)
    if not 1<=every<=1000 or not root.is_dir() or root.is_symlink():raise ValueError('備份目錄須存在，間隔 1–1,000 筆')
    root=root.resolve()
    if root==folder.resolve() or folder.resolve() in root.parents:raise ValueError('備份不能在工作目錄內')
    with lock(folder):
        m,b=guard(folder)
        forecast=backup_forecast(folder,root,every,len(b['queue'])-len(b['checkpoints']))
        m['backup_policy']={'root':str(root),'every':every}
        json_atomic(folder/MANIFEST,m)
        return {'status':'BACKUP_POLICY_SET','every':every,'different_volume':root.stat().st_dev!=folder.stat().st_dev,
                'forecast':forecast,'note':'不同磁碟區未必是不同實體設備'}
def automatic_backup(folder,m):
    policy=m.get('backup_policy')
    if not policy:return
    root=Path(policy['root'])
    if not root.is_dir() or root.is_symlink():raise ValueError('設定的備份位置不可用，已停止；請接回原裝置')
    dest=root/('snapshot-'+uuid.uuid4().hex)
    backup_locked(folder,dest)
def run(folder,fail_after=None):
    folder=Path(folder)
    with lock(folder):
        m,b=guard(folder)
        if b['status'] in ('COMPLETED','EMPTY'):
            publish(folder);return state(folder)
        if b['status']!='APPROVED':raise ValueError('工作尚未核准或恢復覆核')
        env=planning.resources(folder,m['plan']['resources']['required_disk_bytes'])
        if env['status']!='READY':raise ValueError('執行前資源重新檢查不合格')
        if m.get('backup_policy'):
            policy=m['backup_policy'];backup_forecast(folder,Path(policy['root']),policy['every'],len(b['queue'])-len(b['checkpoints']))
        automatic_backup(folder,m)
        json_atomic(folder/'executing.json',{'batch':m['batch'],'state':'RUNNING','at':w.now()})
        # A process exit or exception leaves marker intact. Never auto-resume unknown work.
        policy=m.get('backup_policy')
        def after_commit(n):
            if policy and n%policy['every']==0:automatic_backup(folder,m)
        b=review.run(folder/'job.db',m['batch'],fail_after,max_seconds=m['plan']['budget_seconds'],after_commit=after_commit if policy else None)
        if b['status']=='COMPLETED':publish(folder)
        automatic_backup(folder,m)
        (folder/'executing.json').unlink();sync_dir(folder)
        return state(folder)
def recover(folder):
    folder=Path(folder)
    with lock(folder):
        if (folder/'backup-only').exists():raise ValueError('備份僅供還原')
        # Explicit recovery may let SQLite roll back a hot journal. Never create a missing DB.
        db=folder/'job.db'
        if db.is_symlink() or not db.is_file():raise ValueError('帳本遺失，請使用備份')
        with contextlib.closing(sqlite3.connect(db.resolve().as_uri()+'?mode=rw',uri=True,timeout=3)) as c:
            if c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('帳本完整性檢查失敗')
        m,b=inspect(folder)
        if m['reconcile_required']:raise ValueError('備份還原需先人工核對')
        marker=folder/'executing.json'
        if not marker.exists():return state(folder)
        if load(marker)['batch']!=m['batch']:raise ValueError('中斷標記與批次不符')
        if b['status']=='APPROVED':
            with w.tx(folder/'job.db') as c:
                r=w.batch(c,m['batch']);w.validated_snapshot(c,r)
                w.pause(c,m['batch'],'PAUSED','偵測到未正常結束，需恢復覆核',0)
        elif b['status']=='COMPLETED':
            publish(folder);automatic_backup(folder,m)
        elif b['status'] not in ('PAUSED','HOLD'):raise ValueError('狀態未知，保留檔案')
        marker.unlink();sync_dir(folder)
        return state(folder)
def backup(folder,dest):
    folder,dest=Path(folder),Path(dest)
    with lock(folder):return backup_locked(folder,dest)
def backup_locked(folder,dest):
    """Caller holds the job lock, including optional callback between committed rows."""
    m,b=inspect(folder)
    if dest.exists() or dest.is_symlink():raise ValueError('備份位置已存在')
    if folder.resolve() in dest.resolve().parents:raise ValueError('備份不可在工作目錄內')
    if planning.resources(dest.parent,64*1024**2+2*sum((folder/n).stat().st_size for n in ('source.csv','history.csv',MANIFEST,'job.db')))['status']!='READY':raise ValueError('備份目的地資源不足')
    dest.mkdir()
    atomic(dest/'backup-only',b'backup snapshot only\n')
    with contextlib.closing(read_only(folder/'job.db')) as src,contextlib.closing(sqlite3.connect(dest/'job.db.part')) as dst:src.backup(dst)
    with (dest/'job.db.part').open('rb+') as f:os.fsync(f.fileno())
    os.replace(dest/'job.db.part',dest/'job.db')
    for name in ('source.csv','history.csv',MANIFEST):atomic(dest/name,(folder/name).read_bytes())
    info={'scope':'point_in_time_local_backup','committed':len(b['checkpoints']),'batch_status':b['status'],
          'files':{n:digest(dest/n) for n in ('source.csv','history.csv',MANIFEST,'job.db')}}
    inspect(dest)
    json_atomic(dest/'backup.json',info)
    return {'status':'BACKUP_VERIFIED',**info}
def restore(src,dest):
    src,dest=Path(src),Path(dest);info=load(src/'backup.json')
    if info['scope']!='point_in_time_local_backup' or set(info['files'])!={'source.csv','history.csv',MANIFEST,'job.db'}:raise ValueError('備份清單不符')
    for n,h in info['files'].items():
        if (src/n).is_symlink() or digest(src/n)!=h:raise ValueError('備份雜湊不符')
    inspect(src)
    if dest.exists() or dest.is_symlink():raise ValueError('還原位置已存在')
    if planning.resources(dest.parent,64*1024**2+2*sum((src/n).stat().st_size for n in info['files']))['status']!='READY':raise ValueError('還原目的地資源不足')
    dest.mkdir()
    with lock(dest):
        raw=(src/MANIFEST).read_bytes()
        if w.sha(raw)!=info['files'][MANIFEST]:raise ValueError('還原期間清單變更')
        for n in info['files']:
            if n==MANIFEST:continue
            atomic(dest/n,(src/n).read_bytes())
            if digest(dest/n)!=info['files'][n]:raise ValueError('還原複製期間資料變更')
        # Manifest is the final publication marker; never publish an unguarded restored job.
        m=json.loads(raw);m.pop('backup_policy',None);m['reconcile_required']=True;m['restored_checkpoint_count']=info['committed'];json_atomic(dest/MANIFEST,m)
        return state(dest)
def reconcile(folder,reviewer,reason):
    folder=Path(folder);reviewer=review.label(reviewer,80);reason=review.label(reason,300)
    with lock(folder):
        if (folder/'backup-only').exists():raise ValueError('備份僅供還原')
        m,b=inspect(folder)
        if not m['reconcile_required']:raise ValueError('沒有待核對的還原工作')
        with w.tx(folder/'job.db') as c:
            r=w.batch(c,m['batch'])
            if r['status']=='APPROVED':w.pause(c,m['batch'],'PAUSED','備份還原，需恢復覆核',0)
            w.audit(c,m['batch'],'RESTORE_RECONCILED',reviewer=reviewer,reason=reason)
        m['reconcile_required']=False;json_atomic(folder/MANIFEST,m)
        return state(folder)
def main():
    p=argparse.ArgumentParser();p.add_argument('--job',required=True);sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('create');a.add_argument('history');a.add_argument('source');a.add_argument('--budget',type=float,default=120)
    for name in ('approve','reject','acknowledge','resume','reconcile'):
        a=sub.add_parser(name);a.add_argument('--reviewer',required=True);a.add_argument('--reason',required=True)
    for name in ('status','run','recover'):sub.add_parser(name)
    a=sub.add_parser('backup');a.add_argument('destination')
    a=sub.add_parser('configure-backup');a.add_argument('destination');a.add_argument('--every',type=int,default=100)
    a=sub.add_parser('restore');a.add_argument('source')
    a=p.parse_args()
    try:
        if a.cmd=='create':r=create(a.job,a.history,a.source,a.budget)
        elif a.cmd in ('approve','reject','acknowledge','resume'):r=decision(a.job,a.cmd,a.reviewer,a.reason)
        elif a.cmd=='reconcile':r=reconcile(a.job,a.reviewer,a.reason)
        elif a.cmd=='status':
            with lock(a.job):r=state(a.job)
        elif a.cmd=='backup':r=backup(a.job,a.destination)
        elif a.cmd=='configure-backup':r=configure_backup(a.job,a.destination,a.every)
        elif a.cmd=='restore':r=restore(a.source,a.job)
        else:r={'run':run,'recover':recover}[a.cmd](a.job)
        code=2 if r['status'].startswith('HOLD') or r['status'] in ('PAUSED','RECOVERY_REQUIRED') else 0
    except (ValueError,OSError,sqlite3.Error,KeyError,zipfile.BadZipFile,w.csv.Error) as e:r={'status':'HOLD','reason':str(e)};code=2
    except KeyboardInterrupt:r={'status':'HOLD','reason':'中止；保留工作資料夾'};code=2
    print(json.dumps(r,ensure_ascii=False,indent=2));return code
if __name__=='__main__':sys.exit(main())
