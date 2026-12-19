# v2.0.0 操作、限制與停用

## 一次執行全部驗證
Windows：解壓縮 → 在根目錄執行 scripts/Run.cmd verify-v2。Linux／既有 Python 環境：python -B scripts/verify_v2.py。
需要 Python 3.10+、Node.js（既有 JavaScript 回歸）、64 MiB 可用空間。Playwright 與可啟動的 Chrome／Chromium／Edge 為選用瀏覽器驗收需求，不自動安裝任何軟體。既有 PAD、Excel、瀏覽器個人設定、正式 ERP 均不會被操作。
預設完整 10／100／1,000 筆、各方法 3 次；凍結的舊實作在大樣本較慢。--quick 只跑 10／100 筆，不能冒充完整測試。報告存 reports/verify-v2-*/verification.json，細節另存該次輸出。0 表示本機必要驗證通過（瀏覽器可另列 HOLD），1 表示驗證失敗，2 表示必要環境不足／停止。請讀 JSON 狀態，不能只看退出碼。瀏覽器失敗會使整體失敗，缺少可用瀏覽器則標記 HOLD。
報告包含臨時合成帳本證據；不要上傳整個 reports 目錄。Ctrl+C 停止。

## 實際本機操作（不是測試必須手動的步驟）
操作入口只用自己的新建模擬 DB，勿指定正式資料庫。先檢視待審批次，僅在確定人工核准範圍後使用覆核指令。以下在 lab/ 目錄執行：
```powershell
python -B workflow.py --db practice.db init data/history.csv
python -B workflow.py --db practice.db prepare data/current.csv
python -B review.py --db practice.db queue
```
從待辦取得完整 batch 和 approval_sha256，以下 BATCH、DIGEST 是代稱，不是固定資料：
```powershell
python -B review.py --db practice.db approve BATCH DIGEST --reviewer LOCAL_REVIEWER --reason "確認合成批次與佇列"
python -B review.py --db practice.db execute BATCH
```
READY 可 approve 或 reject；HOLD 可 acknowledge 但永遠不放行，原批次保留。PAUSED 須查核並 resume 後才 execute。若有衝突需更正來源，準備新的批次，禁止改核准佇列。同源重跑不會再次新增交易。
```powershell
python -B workflow.py --db practice.db stop
python -B workflow.py --db practice.db enable
python -B review.py --db practice.db resume BATCH DIGEST --reviewer LOCAL_REVIEWER --reason "已查核帳本與中斷原因"
python -B review.py --db practice.db execute BATCH
```
stop 在下一個逐列交易安全點停止；已提交交易不自動回滾。enable 不會自行執行，也不是恢復核准。工作中斷或錯誤先保留帳本，避免盲目重送。queue 回傳本機待辦清單，沒有 email、外部推播或背景監控。
reviewer 是操作標籤，不是認證或電子簽章。既有 workflow CLI 為相容性保留，能明確執行 PAUSED 的舊流程；新版操作建議使用 review CLI，不宣稱具備正式角色授權或隔離。不要用既有 pipeline / HTTP / PAD 模擬入口當正式提交權限。
原 workflow.status 提供清楚標記的假設性估算；新版不採用該估算作成效證據。
