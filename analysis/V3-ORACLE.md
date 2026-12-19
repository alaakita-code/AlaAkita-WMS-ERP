# v3.0.0 驗收與工程決策

v2 不變的功能規格見 lab/docs/ORACLE.md。新增需求來源：使用者要求設備故障、中途檔案處置、新手、環境與時間預估、易懂視覺化。狀態與安全的規格是本機合成實驗，不是正式企業核准。

| 情境 | 獨立預期 | 驗收方法 |
|---|---|---|
| 尚未核准 | 零新增，無正式輸出 | 自動負向測試 |
| 第一筆提交後程序強制退出 | checkpoint=1，剩餘 2，禁止直接重送；恢復後原預期 3 筆，無重複 | 隔離 subprocess os._exit(97) |
| 第二筆交易尚未提交即退出 | 未完成交易回滾；保留第一筆，核准恢復完成 | 實際子程序退出 |
| 輸出階段磁碟不足 | 正式 ZIP 不存在，保留 .part；帳本完整後重新產生 | ENOSPC 故障注入 |
| 來源、備份、完成品雜湊不符 | HOLD，保留資料，不覆寫 | 實際修改隔離檔案 |
| 備份還原／還原中斷 | 原工作不變，另一份工作 HOLD_RECONCILE；未完整複製無 manifest | 故障注入 |
| 其他執行程序 | 第二程序不得取得 managed 工作鎖 | 子程序鎖測試 |
| 磁碟不足／RAM 不足／未知 | HOLD，工作未建立 | 資源負向測試 |
| 來源或合併帳本超過既有 2 MiB／10,000 筆限制 | HOLD，不能自行分批繞過 | 邊界測試 |
| 估計超過預算、執行超過時間預算 | 建立前 HOLD、執行中在下一安全點 PAUSED | 時鐘／門禁測試 |
| 重跑完成工作 | 舊結果逐項等於帳本與稽核，禁止覆寫 | 重跑及篡改測試 |

## 實作取捨
planning.evaluate() 在單一資料快照上驗證歷史、來源與分類，先讀有上限的 bytes，之後資源門禁與小樣本試跑；create 使用同一 bytes。job.py 只管理新建、本機、單批次工作，封存 SHA-256，以 SQLite checkpoint 作真實進度而非檔案行號。job.lock 由 OS 管理，程序結束自動釋放；僅限所有操作遵循 managed 點位，不防舊 CLI 或惡意 DBA 同時改寫。executing.json 於開始前原子發布，正常完成才移除。工作目錄應位於本機可寫且支援 SQLite 鎖定的儲存裝置。

SQLite transaction 與 checkpoint 維持原子性。recover 先允許 SQLite 恢復 journal，再驗證來源、帳本與 checkpoint；若已完成但輸出中斷，產生新的 .part，驗證後發布 final，不覆寫既有 final。JSON 與輸出 fsync；POSIX 目錄同步，Windows 不宣稱具備強制斷電持久性保證。低階 schema/檔案直接修改不在信任邊界，不宣稱敵對驗證或簽章。

備份不可直接執行，使用 SQLite backup API 而非複製運作中的 db 檔。還原時 manifest 最後發布且包含核對門禁。備份是時間點資料，真實外部 ERP 可能已發生不可見提交；如果缺少證據，保持 HOLD，禁止從 stale snapshot 自動重送。硬體完全失效、停電、實體 Windows 設備故障 NOT RUN。

## 測試可信度
目標突變僅在暫存副本修改一處關鍵防護。先跑原始單一測試，基準通過才跑突變。KILLED 表示測試失敗或業務執行錯誤，若 import／syntax／runner 錯誤不得認列；SURVIVED 需補防護或獨立測試，不降低驗收。非全域 mutation score。
統一輸出 recovery.json（名稱、預期、實際判定、狀態、耗時）、mutation.json、demo.json、comparison.json、verification.json、dashboard.html。原始錯誤日誌留本機 reports/。歷史的 red evidence 及 Windows PAD／瀏覽器紀錄保留，但不得冒充新版實機測試。

## 選用自動備份
configure_backup() 一次定義已存在的目的根目錄及間隔；先估計快照數量與保守空間需求，run() 重查。after_commit 回呼在已完成提交之後執行，快照不併入主交易、不覆寫、不自動刪除。預設不設定真實設備路徑（須人員選擇），同裝置快照不能防硬體故障。備份錯誤保留執行標記和 checkpoint；還原刪除原裝置設定。週期備份保證的是快照內已確認的資料，不保證零資料遺失。測試使用隔離目錄，並非真實物理裝置故障。
