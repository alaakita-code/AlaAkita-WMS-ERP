"""Paired time study. No assumed baseline and no fabricated human savings."""
import argparse,csv,decimal,json,math,statistics,sys
from pathlib import Path
FIELDS=('pair_id','input_sha256','rows','method','scope','human_active_seconds','wait_seconds','elapsed_seconds','interventions','errors','rework','maintenance_seconds')
TIMES=FIELDS[5:8]+('maintenance_seconds',)
COUNTS=('rows','interventions','errors','rework')
def parse(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f,strict=True)
        if tuple(r.fieldnames or ())!=FIELDS:raise ValueError('量測 CSV 標頭不符')
        pairs={}
        for n,row in enumerate(r,2):
            if None in row or any(v is None for v in row.values()):raise ValueError(f'第 {n} 列欄位數不符')
            import re
            if not re.fullmatch(r'[A-Z0-9_-]{1,40}',row['pair_id']) or not re.fullmatch(r'[a-f0-9]{64}',row['input_sha256']):
                raise ValueError(f'第 {n} 列識別碼或來源雜湊不符')
            if row['method'] not in ('MANUAL','AUTOMATED') or row['scope'] not in ('SYNTHETIC','OBSERVED'):
                raise ValueError(f'第 {n} 列方法或來源不符')
            for k in COUNTS:
                if not re.fullmatch(r'0|[1-9][0-9]{0,8}',row[k]):raise ValueError(f'第 {n} 列計數不合法')
                row[k]=int(row[k])
            if row['rows']<=0:raise ValueError('資料筆數必須大於 0')
            for k in TIMES:
                try:v=decimal.Decimal(row[k])
                except decimal.InvalidOperation:raise ValueError(f'第 {n} 列秒數不合法')
                if not v.is_finite() or not 0<=v<=864000:raise ValueError(f'第 {n} 列秒數不合法')
                row[k]=float(v)
            if row['human_active_seconds']+row['wait_seconds']>row['elapsed_seconds']+1e-8:
                raise ValueError('有效操作加非重疊等待不可超過端到端時間')
            pair=pairs.setdefault(row['pair_id'],{})
            if row['method'] in pair:raise ValueError('配對方法重複')
            pair[row['method']]=row
        return pairs

def summarize(path):
    pairs=parse(path)
    if not pairs:return {'status':'NOT RUN','pairs':0,'human_savings':None,'note':'尚無實際配對量測'}
    results=[];scopes=set()
    for k,pair in pairs.items():
        if set(pair)!= {'MANUAL','AUTOMATED'}:raise ValueError('缺少配對方法')
        m,a=pair['MANUAL'],pair['AUTOMATED']
        if any(m[x]!=a[x] for x in ('input_sha256','rows','scope')):raise ValueError('配對來源、筆數或範圍不一致')
        scopes.add(m['scope'])
        results.append({k:m[k]-a[k] for k in TIMES+('interventions','errors','rework')})
    if len(scopes)!=1:raise ValueError('不可混合合成與觀察資料')
    scope=scopes.pop()
    return {'status':'VERIFIED_INPUT','scope':scope,'pairs':len(results),
            'median_paired_difference':{k:statistics.median(r[k] for r in results) for k in results[0]},
            'human_savings':None,'note':'差值為人工組減自動組；來源由填表者聲明，未獨立核實。非因果效益或正式導入結論。'}
def main():
    p=argparse.ArgumentParser();p.add_argument('csv');a=p.parse_args()
    try:r=summarize(a.csv);code=2 if r['status']=='NOT RUN' else 0
    except (ValueError,OSError,csv.Error) as e:r={'status':'HOLD','reason':str(e)};code=2
    print(json.dumps(r,ensure_ascii=False,indent=2));return code
if __name__=='__main__':sys.exit(main())
