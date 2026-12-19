"""Machine-readable per-case result; full trace stays local; public fields are sanitized."""
import argparse,json,sys,time,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXPECT={
 'test_final_backup_failure_retry_without_reposting':'完成後備份失敗時重新備份、不重複交易',
 'test_periodic_backup_recoverable_checkpoint':'週期快照包含已提交筆數，還原 HOLD 後續跑',
 'test_backup_target_failure_stops_after_commit':'備份寫入失敗保留第一筆 checkpoint，核准後重跑',
 'test_backup_forecast_refuses_low_space':'自動備份空間不足拒絕設定',
'test_backup_never_directly_executable':'備份不能直接執行',
'test_backup_restore_requires_reconciliation':'還原後 HOLD，核對後續跑，原帳本不變',
'test_bad_backup_and_missing_disk':'損毀備份及遺失帳本不得重建或續跑',
'test_crash_after_commit':'子程序於第一筆提交後以 97 結束；恢復確認一筆，完成三筆',
'test_crash_inside_transaction':'第二筆交易中強制結束；未提交筆回滾，完成三筆',
'test_disk_full_export_recovery':'模擬 ENOSPC，正式檔不存在，完成後再重建輸出',
'test_existing_job_no_overwrite':'已存在工作及清單原樣保留',
'test_lock_other_process':'第二程序不能取得工作鎖',
'test_no_approval_no_output':'未核准不提交、不輸出',
'test_preflight_combined_limit':'超出合併帳本上限時不建立工作',
'test_preflight_conflict_preserves_input':'資料衝突時不建立工作',
'test_preflight_estimate_over_budget':'估計超預算時 HOLD',
'test_preflight_low_resources_and_no_job':'不足 RAM 時 HOLD 且不建立工作',
 'test_preflight_low_disk':'剩餘磁碟不足時 HOLD 且不建立工作',
 'test_preflight_unknown_ram':'無法量測 RAM 時 HOLD 且不建立工作',
'test_preflight_oversize_refused':'來源超過 2 MiB 時拒絕',
'test_restore_interrupted_before_manifest_is_not_runnable':'還原中斷不得發布可執行清單',
'test_restore_no_bypass':'備份還原未核對不得啟動',
'test_tampered_source_and_result':'輸入或輸出變更時拒絕覆寫',
'test_time_budget_at_transaction_boundary':'超時在逐筆安全點暫停',
}
class Result(unittest.TextTestResult):
    def startTest(self,test):self.started=time.perf_counter();super().startTest(test)
    def addSuccess(self,test):super().addSuccess(test);self.record(test,'PASS','符合獨立斷言')
    def addFailure(self,test,err):super().addFailure(test,err);self.record(test,'FAILED',err[0].__name__)
    def addError(self,test,err):super().addError(test,err);self.record(test,'ERROR',err[0].__name__)
    def addSkip(self,test,reason):super().addSkip(test,reason);self.record(test,'SKIPPED','未執行')
    def record(self,test,status,actual):
        name=test.id().rsplit('.',1)[-1];self.records.append({'case':name,'expected':EXPECT.get(name,'see test oracle'),'actual':actual,'status':status,'duration_seconds':time.perf_counter()-self.started})
class Runner(unittest.TextTestRunner):
    def _makeResult(self):
        r=super()._makeResult();r.records=[];return r
def run(out):
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(ROOT/'lab'))
    suite=unittest.defaultTestLoader.discover(str(ROOT/'lab/tests'),pattern='test_job_v3.py')
    with (out/'recovery.log').open('w',encoding='utf-8') as f:r=Runner(stream=f,resultclass=Result,verbosity=2).run(suite)
    report={'status':'PASS' if r.wasSuccessful() and len(r.records)==len(EXPECT) and all(x['status']=='PASS' for x in r.records) else 'FAILED',
            'scope':'local process and injected faults; not device/power failure','cases':r.records}
    (out/'recovery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"{report['status']} | {sum(x['status']=='PASS' for x in r.records)}/{len(r.records)}")
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();sys.exit(run(a.out))
