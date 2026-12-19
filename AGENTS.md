# 專案維護與驗收

- 只處理合成資料／本機實驗；正式 ERP、企業授權及財務／實物庫存均 HOLD。不得以假設人工時間作實績。
- 入口：python -B scripts/verify_v2.py；--quick 為不完整效能樣本。Windows scripts/Run.cmd verify-v2。報告不入公開版。
- 核心規則 lab/docs/ORACLE.md；v2 設計與安全邊界 docs/analysis/V2-DESIGN.md；操作 docs/V2-OPERATIONS.md。
- 不刪原始測試，不自動弱化 gate。效能 Observe；功能驗收依既有獨立 oracle。
- workflow.execute() 的快取只能使用同一連線、鎖內 data_version 判定；外部提交重新全量驗證，trigger 停用快取；逐筆原子提交不得改為一次批次提交。
- review.py 是受控本機操作入口；demo_v2.py 使用明確合成覆核，不得當作真實人工核准。舊 CLI 保持相容。
- benchmarks/reference_workflow.py 是 v1.3.0 凍結參考，勿修改取得效能 PASS。新測試與基準分開。
- public/index.html 與 public/case-study/index.html 保留歷史頁面；v2 由 benchmarks/render_v2.py 產生，來源是已封存的合成 evidence/v2。
- Browser gate HOLD 不代表通過；Windows 實機 PAD 與瀏覽器歷史資料不可冒充新程式驗收。禁止上傳私人原始資料、帳本、CV、環境路徑、金鑰及 reports/。

## v3
- 首選完整入口 scripts/Run.cmd verify / python -B scripts/verify_v3_1.py；新手練習 scripts/Run.cmd demo；操作 scripts/Run.cmd operator。遠端 CI 僅提供手動觸發樣板，未啟用。
- managed 單批次 job.py：所有新增操作走 job.lock，不得用舊 CLI 修改該工作。checkpoint 為進度判定；executing.json 未清除必須中斷檢查，備份不得執行，還原 manifest 最後發布且預設 HOLD_RECONCILE。
- 原始來源不可覆寫；部分輸出 .part 保留，只有已驗證完成的 ZIP 可交付。備份儲存裝置由人決定；不能保證硬體故障復原。
- planning.py 資源與時間僅為可驗證的本機門禁與保守估算，禁止外推正式工時。執行預算於逐筆邊界檢查。
- 突變測試只改暫存副本；既有 oracle、基準、公開歷史頁面不修改。詳見 docs/analysis/V3-ORACLE.md、docs/START-V3.md。

## v3.0.1 環境門禁
- 新完整入口 scripts/Run.cmd verify 或 python -B scripts/verify_v3_1.py。先啟動瀏覽器再做長時間完整驗收；HOLD 不得當作 PASS。
- 沿用成功啟動的既有瀏覽器，缺 Playwright 只安裝於專案虛擬環境；受限下載不繞過，現場狀態變更才 --retry-browser。--offline 禁止安裝，--core-only 不宣稱 UI 驗收。
- 本機 reports、安裝環境、拒絕狀態不可公開。保留原本 v3 驗收入口供歷史重現。

## v3.0.2
- 報告收據統一 POSIX 分隔符，讀取時接受 Windows 分隔符並驗證範圍；子檢查失敗必須保留原因、紀錄與退出碼。SQLite 連線不得依賴 GC 關閉，文字檔明確指定 UTF-8。

## v3.0.3 作品公開範圍
- 根 VERSION 表示作品發布版；核心 Windows 既有驗收 v3.0.2，不回填為新版核心驗收。Cloudflare output directory 僅 public/release；舊 public 根頁與歷史頁保留於 GitHub。
- README 專注專案、設計、證據與限制；操作手冊放 docs/，不公開對話、履歷、私人環境與日誌。
- 作品頁與 README 由 benchmarks/render_release.py、render_readme.py 依同一來源產生，發布前必須通過 scripts/verify_release.py；不可用靜態測試冒充瀏覽器驗收。
