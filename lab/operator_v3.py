"""Local menu; real decisions are explicit. No automatic retry, no production system."""
from pathlib import Path
import json,sys,sqlite3,zipfile
import job,planning
def show(r):
    print('\n狀態：',r['status'])
    if 'planned' in r:print(f"待辦 {r['planned']} 筆｜已確認 {r['committed']} 筆｜剩餘 {r['pending']} 筆｜結果 {r['result']}")
    if 'plan' in r:r=r['plan']
    if 'source_rows' in r:print(f"來源 {r['source_rows']} 筆｜可新增 {r['new_rows']} 筆｜預估 {r['estimated_seconds']} 秒（非保證）")
    if 'forecast' in r:print('預估快照數：',r['forecast']['estimated_snapshots'],'｜預留磁碟 MiB：',round(r['forecast']['required_disk_bytes']/1024**2,1), '｜不同磁碟區：',r['different_volume'])
    if r.get('reason'):print('原因：',r['reason'])
def askpath(label):return Path(input(label+'：').strip().strip('"'))
def main():
    print('本機模擬交易操作；真實 ERP 不適用。停止：Ctrl+C。')
    p=askpath('工作資料夾（新建請指定不存在的路徑）')
    while True:
        print('\n1. 檢查與試跑（不建立工作）  2. 建立工作  3. 查看狀態\n4. 核准  5. 開始／完成輸出  6. 中斷檢查\n7. 恢復覆核  8. 備份  9. 還原至新工作\n10. 核對還原  11. 退回  12. 確認 HOLD  13. 設定自動備份  0. 離開')
        a=input('選擇：').strip()
        if a=='0':return
        try:
            if a in ('1','2'):
                h=askpath('歷史 CSV');s=askpath('來源 CSV');budget=float(input('時間預算秒數（預設 120）：').strip() or '120')
                r=planning.evaluate(h,s,p.parent,budget)[0] if a=='1' else job.create(p,h,s,budget)
            elif a=='3':
                with job.lock(p):r=job.state(p)
            elif a in ('4','7','10','11','12'):
                with job.lock(p):show(job.state(p))
                label=input('操作標籤（非電子簽章）：');reason=input('原因：')
                if input('確認此本機模擬決策？輸入 YES：')!='YES':continue
                r=job.reconcile(p,label,reason) if a=='10' else job.decision(p,{'4':'approve','7':'resume','11':'reject','12':'acknowledge'}[a],label,reason)
            elif a=='5':
                r=job.run(p)
            elif a=='6':r=job.recover(p)
            elif a=='13':r=job.configure_backup(p,askpath('已存在的備份根目錄（建議不同實體裝置）'),int(input('每幾筆提交備份（預設 100）：').strip() or '100'))
            elif a=='8':r=job.backup(p,askpath('新備份資料夾（建議不同實體裝置）'))
            elif a=='9':r=job.restore(askpath('備份資料夾'),p)
            else:print('請選擇清單中的項目');continue
            show(r)
        except (ValueError,OSError,sqlite3.Error,zipfile.BadZipFile,KeyError) as e:print('已停止，請保留檔案：',e)
if __name__=='__main__':
    try:main()
    except (KeyboardInterrupt,EOFError):print('\n已離開；如有中斷請先執行中斷檢查。')
