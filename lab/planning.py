"""Read-only input checks and isolated, same-disk pilot. No ERP/network."""
import argparse, shutil, sys, tempfile, time, os, json, math
from pathlib import Path
import workflow as w
LIMIT_BYTES=2*1024**2
MAX_ROWS=10000
MIN_RAM=128*1024**2
PILOT_ROWS=50
def read_bound(p):
    with Path(p).open('rb') as f:raw=f.read(LIMIT_BYTES+1)
    if len(raw)>LIMIT_BYTES:raise ValueError('單一檔案超過 2 MiB')
    return raw
def available_ram():
    try:
        if sys.platform=='win32':
            import ctypes
            class MEM(ctypes.Structure):
                _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(x,ctypes.c_ulonglong) for x in ('total','avail','page_total','page_avail','virtual_total','virtual_avail','extended')]
            m=MEM();m.length=ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):return m.avail
        elif sys.platform.startswith('linux'):
            for line in Path('/proc/meminfo').read_text().splitlines():
                if line.startswith('MemAvailable:'):return int(line.split()[1])*1024
        elif hasattr(os,'sysconf'):
            return os.sysconf('SC_AVPHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
    except (OSError,ValueError,AttributeError,KeyError):pass
    return None
def resources(parent,bytes_required):
    free=shutil.disk_usage(parent).free;ram=available_ram()
    return {'python':sys.version.split()[0],'free_disk_bytes':free,'required_disk_bytes':bytes_required,
            'available_ram_bytes':ram,'minimum_ram_bytes':MIN_RAM,'cpu_visible':os.cpu_count(),
            'status':'READY' if sys.version_info>=(3,10) and free>=bytes_required and ram is not None and ram>=MIN_RAM else 'HOLD'}
def evaluate(history,source,parent,max_seconds=120):
    """Return the plan plus exact bytes used. Memory and time bounds are lab policy, not guarantees."""
    if not math.isfinite(max_seconds) or not 1<=max_seconds<=3600:raise ValueError('時間預算須 1–3600 秒')
    parent=Path(parent)
    if not parent.is_dir():raise ValueError('目標上層目錄不存在')
    h,s=read_bound(history),read_bound(source)
    hr,sr=w.parse(h),w.parse(s);r=w.classify(sr,hr)
    combined=w.csv_bytes(hr+r['queue'])
    need=64*1024**2+8*(len(h)+len(s)+len(combined))
    env=resources(parent,need)
    out={'status':'HOLD','resources':env,'history_rows':len(hr),'source_rows':len(sr),'new_rows':len(r['queue']),
         'counts':r['counts'],'source_sha256':w.sha(s),'history_sha256':w.sha(h),'budget_seconds':max_seconds,
         'pilot':None,'estimated_seconds':None,'scope':'local synthetic workflow; no human or remote ERP timing'}
    if env['status']!='READY':out['reason']='必要資源不足或無法取得可用記憶體';return out,h,s
    if r['status']=='HOLD':out['reason']='批次有衝突或非法資料，禁止分拆繞過';return out,h,s
    if len(hr)+len(r['queue'])>MAX_ROWS or len(combined)>LIMIT_BYTES:
        out['reason']='合併帳本超出既有 10,000 筆／2 MiB 驗證上限';return out,h,s
    if not r['queue']:
        out['status']='READY';out['estimated_seconds']=0;return out,h,s
    # Full history, bounded ready subset on same destination volume, no writes to operational job.
    sample=r['queue'][:PILOT_ROWS]
    with tempfile.TemporaryDirectory(prefix='pilot-',dir=parent) as t:
        p=Path(t);(p/'h.csv').write_bytes(h);(p/'s.csv').write_bytes(w.csv_bytes(sample))
        start=time.perf_counter();w.init(p/'pilot.db',p/'h.csv');b=w.prepare(p/'pilot.db',p/'s.csv')
        w.approve(p/'pilot.db',b['id'],b['approval_sha256']);res=w.execute(p/'pilot.db',b['id'])
        elapsed=time.perf_counter()-start
        if res['status']!='COMPLETED' or res['posted']!=len(sample):raise ValueError('試跑結果與獨立預期不符')
    # conservative heuristic: scale full pilot incl fixed cost, 3x margin, minimum 1 sec.
    estimate=max(1,elapsed*len(r['queue'])/len(sample)*3)
    out.update(pilot={'rows':len(sample),'seconds':elapsed},estimated_seconds=estimate,
               status='READY' if estimate<=max_seconds else 'HOLD')
    if out['status']=='HOLD':out['reason']='預估超過時間預算，請先評估設備或調整核准的預算'
    return out,h,s
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('history');p.add_argument('source');p.add_argument('--target',default='.');p.add_argument('--budget',type=float,default=120);a=p.parse_args()
    try:r,_,_=evaluate(a.history,a.source,a.target,a.budget)
    except (ValueError,OSError,w.csv.Error,w.sqlite3.Error) as e:r={'status':'HOLD','reason':str(e)}
    print(json.dumps(r,ensure_ascii=False,indent=2));sys.exit(0 if r['status']=='READY' else 2)
