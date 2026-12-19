# 公開驗收證據
- windows-scenarios.csv：由使用者上傳的 Windows 產出 HTML 驗收表抽取，16 個唯一案例均 PASS；保留案例 ID、方法與結果，不包含本機路徑及執行識別碼。
- summary.json：彙整已驗證範圍，標明 Windows 終端機與報告是使用者提供的證據；不代表遠端控制 Windows，也不代表正式 ERP 連線。
- 原始 Windows 報告與 Linux 報告逐位元相同；SHA-256 置於 summary.json，證明比對時內容一致，不能獨立證明來源真偽。
- Windows 原始 audit.csv、result.json、unit-tests.txt 未提供，不用 Linux 產物冒充。Windows PAD 原始截圖與私人路徑不公開。
- lab/tests/fixtures/accepted-audit.json 的操作時間改為固定合成時間；事件、交易 ID、預期分類不變。已驗收帳本 CSV 保留合成原值及雜湊。原程式及測試原始碼未變更。
- portfolio-check.json：公開套件本身的重新驗證摘要，不與 Windows 原始驗收混淆。
- windows-browser-v1.2.0.json：Windows Chromium 三尺寸 21/24（FAILED），保留原失敗紀錄。
- windows-browser-v1.2.1.json：使用者原始報告（保留原始位元組），三尺寸各 8/8、合計 24/24 PASS、退出碼 0。已驗證頁面 SHA-256 與本套件一致；報告來源為使用者，並非獨立實機重跑。未附原始截圖或私人資料。

## v1.3.0 新增
benchmark-v1.3.0.json／csv 為 Linux 本機合成基準實際量測，來源、oracle 及歷史資料 SHA-256 均在 JSON；透過 benchmarks/benchmark.py 可重現固定測試資料。沒有人工工時或真實 ERP 證據。

## v2.0.0
新增 v2/ 目錄，保存實測前後比較、cProfile、整合示範及本機驗證摘要。所有資料為合成；不包含真正人工量測或正式 ERP 操作。

## v3.0.0
新增 v3/：最終完整實測、開發 checkpoint、故障復原、突變、效能與新手示範資料。只有合成資訊，不含實際工作帳本或備份檔。

v3.0.1: evidence/v3.0.1 包含實際安裝拒絕紀錄、安全前置門禁 HOLD、獨立核心驗收 CORE_VERIFIED；不代表新版瀏覽器通過。原始日誌及本機下載拒絕狀態不納入公開包。

## v3.0.2
- windows-v3.0.2-verification.json：使用者完整 Windows 報告的欄位白名單摘要；不含本機路徑、執行識別碼、裝置容量或私人紀錄。20/20 為巢狀驗收項目計數，不是獨立個案數。
- v3-portability-verification.json：開發端核心與使用者 Windows 驗收分列；歷史失敗根因未獨立確認。

## v3.0.3
- pad-acceptance.json：早期 Windows PAD 合成 ERP 實機畫面與稽核文字整理；非原始 PAD 匯出檔。交易 ID 及未知狀態為注入測試。
- public/release/project-evidence.json：依既有量測及驗收證據產生的精簡資料。release-page-check.json 為 v3.0.2 當時的發布檢查快照；其中發布狀態非目前線上狀態。
- 核心與原始驗收證據不因作品版本更新而改寫。
