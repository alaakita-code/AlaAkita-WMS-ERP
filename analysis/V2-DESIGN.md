# v2.0.0 工程決策

## 問題與根因
v1.3.0 cProfile 100 筆／70 新增：classify 71 次、validate 28,755 次、check_integrity 71 次、ledger 72 次。實測顯示主要成本是每次寫入前重跑完整分類及完整性檢查。參考原始碼凍結在 benchmarks/reference_workflow.py，僅供比較；不是正式執行入口。

## v1.4.0：最小可逆改善
execute() 保持每列 BEGIN IMMEDIATE、提交與 checkpoint/audit 原子性；保留每列狀態／停用檢查。使用同一 SQLite 連線，在取得寫入鎖後比較 PRAGMA main.data_version；其他連線有提交則完整呼叫 validated_snapshot() 再重建佇列。自己的已成功交易才更新快照。偵測自訂 trigger 或無有效 data_version 時不使用快取。退出、失敗、暫停皆不保留快取到下次執行。原核准雜湊與源、帳本、checkpoint 的全量檢查仍是驗證基準。完成狀態重跑維持原行為；本機資料庫假設未被非 SQLite 手段直接改寫或替換；不防惡意 DBA。
依據：SQLite 文件 https://www.sqlite.org/pragma.html#pragma_data_version；同連線提交與外部連線提交行為已用獨立測試查證。
高風險規則：外部衝突、來源修改、歷史或 checkpoint 遺失、停用、同 ID 同值插入、自訂 trigger、稽核寫入失敗回滾；新增測試保留原規格。24 組固定種子差異案例比較完整帳本、checkpoint、批次與時間以外的稽核欄位。耗時比較採三次中位數、固定資料、交錯順序，效能門禁仍 Observe。

## v1.5.0：例外審查
review.queue() 產生待辦；review.decide() 明確 approve/reject/acknowledge/resume，記錄雜湊、原因與操作標籤；review.run() 拒絕尚未覆核恢復的 PAUSED。拒絕及確認不寫入交易資料。恢復後仍由 execute 做鎖內重新驗證。既有低階 CLI 保留，不構成角色隔離。
通知為本機 JSON 待辦及非零退出碼，不包含常駐服務、電子郵件、真實驗證或正式角色權限。

## v1.6.0：量化成效
lab/metrics.py 與 data/time-study-template.csv：配對同筆數、同來源 SHA-256、同資料範圍；量測有效人工操作、非重疊等待及端到端秒數、介入、錯誤、重工及維護秒數。維護秒數獨立，不硬加到批次時間。每組配對以人工組減自動組，再取中位數；不計算省工百分比，不宣稱因果。SYNTHETIC 與 OBSERVED 不可混合；OBSERVED 由填表者聲明，尚未獨立確認。沒有樣本則 NOT RUN。現場需要人員確認規格、樣本及測量，不能代替真實業務證據。

## v2.0.0：整合交付
verify_v2.py 是整合驗證入口：既有 Python 情境、原始 JS、研究門禁、差異、合成例外 E2E、實測比較及三個展示頁瀏覽器 gate。報告不自動上傳。public/v2/index.html 由封存證據產生；原首頁及 v1.3.0 研究頁保留驗收基準。GitHub／Cloudflare 只建議部署 public/，新版路徑 /v2/。工作區驗收不等於正式上線。
