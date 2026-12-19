"""Independent Excel/PAD handoff guard. No Excel or PAD runtime dependency."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
from pipeline import HEADER,classify,read_csv
def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def stage(current,history):
    c,h=read_csv(current),read_csv(history)
    if any(len(r)!=6 for r in c+h):raise ValueError('欄位數錯誤，不送入 Excel')
    if any(len(x)>2000 or any(ord(ch)<32 for ch in x) for r in c+h for x in r):raise ValueError('欄位過長或含控制字元')
    expected=classify(c,h)
    return {'header':list(HEADER),'current':[list(r) for r in c],'history':[list(r) for r in h],
            'expected_status':expected['status'],'expected_counts':expected['counts'],
            'expected_queue':[list(r) for r in expected['queue']] if expected['status']=='READY' else []}
def compare(current,history,actual):
    spec=stage(current,history)
    if actual.get('status')!=spec['expected_status']:raise ValueError('Excel 狀態與獨立判定不符')
    if actual.get('queue')!=spec['expected_queue']:raise ValueError('Excel 佇列與獨立判定不符')
    if actual.get('counts')!=spec['expected_counts']:raise ValueError('Excel 分類計數與獨立判定不符')
    return spec
def packet(current,history,actual,source='VBA_REPORTED'):
    spec=compare(current,history,actual)
    if spec['expected_status']!='READY':raise ValueError('非 READY，不產生 PAD 封包')
    content={'version':'1.2.0','mode':'LOCAL_MOCK_ONLY','source':source,'current':spec['current'],'history':spec['history'],'queue':spec['expected_queue']}
    return {'content':content,'sha256':digest(content)}
def check_packet(p):
    if digest(p['content'])!=p['sha256']:raise ValueError('封包雜湊不同')
    c=p['content']
    if c.get('mode')!='LOCAL_MOCK_ONLY':raise ValueError('僅模擬封包')
    r=classify([tuple(x) for x in c['current']],[tuple(x) for x in c['history']])
    if r['status']!='READY' or [list(x) for x in r['queue']]!=c['queue']:raise ValueError('封包與交易規則不一致')
    return c
def exclusive(path,v):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2)
def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    for name in ('stage','compare','packet','simulate'):
        q=s.add_parser(name);q.add_argument('current');q.add_argument('history')
        if name in ('compare','packet'):q.add_argument('actual')
        if name in ('stage','packet','simulate'):q.add_argument('output')
    q=s.add_parser('queue');q.add_argument('packet');q.add_argument('output')
    a=p.parse_args()
    try:
        if a.cmd=='queue':
            r=check_packet(json.loads(Path(a.packet).read_text(encoding='utf-8-sig')))
            with Path(a.output).open('x',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(HEADER);w.writerows(r['queue'])
        elif a.cmd=='stage':r=stage(a.current,a.history);exclusive(a.output,r)
        elif a.cmd=='simulate':
            spec=stage(a.current,a.history)
            actual={'status':spec['expected_status'],'counts':spec['expected_counts'],'queue':spec['expected_queue']}
            r=packet(a.current,a.history,actual,'PYTHON_SIMULATION_NOT_VBA');exclusive(a.output,r)
        else:
            actual=json.loads(Path(a.actual).read_text(encoding='utf-8-sig'))
            if a.cmd=='compare':r=compare(a.current,a.history,actual)
            else:r=packet(a.current,a.history,actual);exclusive(a.output,r)
        print(json.dumps({'status':'VERIFIED','result':r},ensure_ascii=False));return 0
    except (ValueError,OSError,KeyError,TypeError,csv.Error) as e:
        print(json.dumps({'status':'HOLD','error':str(e)},ensure_ascii=False));return 2
if __name__=='__main__':sys.exit(main())
