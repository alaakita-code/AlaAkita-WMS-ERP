"""Beginner-friendly synthetic demonstration, zero real transaction or human approval."""
import argparse,datetime as dt,json,sys
from pathlib import Path
import job
ROOT=Path(__file__).resolve().parent
def run(out):
    out.mkdir(parents=True,exist_ok=False)
    p=out/'practice';b=out/'backup';r=out/'restored'
    timeline=[]
    def record(label,state,expected):
        if state['status']!=expected:raise AssertionError(label)
        item={'step':label,'status':state['status']}
        for k in ('planned','committed','pending','posted','result','estimated_seconds'):
            if k in state:item[k]=state[k]
        timeline.append(item)
        print(f"{label}：{state['status']}",flush=True)
    plan=job.create(p,ROOT/'data/history.csv',ROOT/'data/current.csv')
    record('執行前檢查與準備',plan,'READY')
    record('模擬核准（僅測試）',job.decision(p,'approve','SIM_TEST','scripted synthetic review'),'APPROVED')
    caught=job.run(p,1);record('模擬中斷，保留第一筆',caught,'PAUSED')
    assert caught['committed']==1 and caught['pending']==2 and not (p/'result.zip').exists()
    record('建立並驗證時間點備份',job.backup(p,b),'BACKUP_VERIFIED')
    record('還原至新工作資料夾',job.restore(b,r),'HOLD_RECONCILE')
    try:job.run(r)
    except ValueError:timeline.append({'step':'未核對還原遭拒絕','status':'EXPECTED_BLOCK'})
    else:raise AssertionError('restore auto-executed')
    record('模擬核對備份範圍',job.reconcile(r,'SIM_TEST','isolated mock snapshot only'),'PAUSED')
    record('模擬恢復覆核',job.decision(r,'resume','SIM_TEST','validated isolated snapshot'),'APPROVED')
    final=job.run(r);record('續跑剩餘兩筆，結果驗證',final,'COMPLETED')
    assert final['committed']==3 and final['pending']==0 and final['posted']==3 and final['result']=='VERIFIED'
    record('重跑不重複交易',job.run(r),'COMPLETED')
    report={'status':'PASS','scope':'synthetic mock, scripted approvals, local backup (not physical device failure)',
            'timeline':timeline,'planned':3,'committed_before_pause':1,'remaining_before_resume':2,
            'committed_final':3,'duplicate_posted':0,'pilot':plan['plan']['pilot'],'estimated_seconds':plan['plan']['estimated_seconds'],
            'time_budget_seconds':plan['plan']['budget_seconds'],'physical_device_failure':'NOT RUN'}
    job.json_atomic(out/'demo.json',report)
    print('練習完成。已確認結果：restored/result.zip；原工作仍暫停且保留。',flush=True)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path);a=p.parse_args()
    target=a.out or ROOT.parent/'reports'/('beginner-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    try:
        run(target);print('報告：',target)
    except (ValueError,OSError,AssertionError) as e:print('HOLD:',type(e).__name__,str(e));sys.exit(2)
