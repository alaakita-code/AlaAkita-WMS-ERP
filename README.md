# AlaAkita WMS–ERP Quality Lab v3.0.2

**最新作品展示**：[發布頁](public/release/index.html) · [匿名驗收摘要](public/release/verification.json)。Cloudflare Pages 根路徑將導向 /release/；歷史頁保留。發布頁獨立驗收：Windows 雙擊 Run-Release-Check.cmd；僅檢查新增頁面，不重跑已驗收交易流程。開發端結構 PASS，瀏覽器環境 HOLD；使用者另於 Windows 完成發布頁實機驗收（VERIFIED、exit 0，來源為終端機回報，未另取得詳細瀏覽器 JSON）。遠端部署結果另行驗證。

**v3.0.2 跨平台相容性修補**：已修正 Windows 報告路徑分隔符、基準測試 SQLite 讀取連線未明確關閉、部分 UTF-8 檔案讀取缺少編碼的問題。完整報告保留下層檢查及失敗紀錄。Windows v3.0.1 實測為瀏覽器 READY、下層回歸 FAILED；尚無該次下層錯誤全文，因此未能獨立確認 v3.0.1 的確切失敗根因。開發端核心驗收與 Windows 完整驗收分開。既有報告及資料不須刪除。

**Windows v3.0.2 完整驗收（2026-12-20，台灣時間）**：使用者提供的完整 JSON 報告為 VERIFIED、browser PASS、exit 0，20/20 檢查項目 PASS（包含巢狀項目，不視為獨立測試）。Python 回歸 82/82、HTTP 情境 16/16、基準單元 11/11、五個瀏覽器驗收關卡 PASS。既有 Chromium 成功啟動、無修復或重新安裝。詳見 [匿名驗收摘要](evidence/windows-v3.0.2-verification.json)。原 v3.0.0 公開頁與歷史證據未改動；不代表正式 ERP、硬體或人工工時已驗收。

**v3.0.1 環境門禁**：先用 `Run-Verify.cmd`（或 `python -B verify_v3_1.py`）做實際瀏覽器啟動及必要的自動修復；下載遭拒或啟動失敗會在長時間測試前 HOLD。詳見 [環境處理](docs/BROWSER-PREFLIGHT.md)。舊 v3.0.0 執行與證據範圍保留。

**新版入口**：[新手開始頁](START-HERE.html)、[流程自動化與故障復原](public/v3/index.html)。初次先執行 Run-Demo.cmd，完整驗證 Run-Verify.cmd，本機操作 Run-Operator.cmd。詳見 [新手與故障處置](docs/START-V3.md)、[驗收規格](analysis/V3-ORACLE.md)、[持續整合](docs/CI-V3.md)。本版只做合成資料與本機，不操作真實 ERP、機器或 PAD，沒有新增付費服務。下列 v2/v1 內容為歷史基準。

**新版入口**：開啟 [流程改善與自動驗證](public/v2/index.html)。一次執行完整本機驗證：Windows `Run-Verify.cmd` 或 `python -B verify_v2.py`。

已整合交易瓶頸最佳化、明確例外覆核、配對時間量測及自動驗證。詳見 [操作說明](docs/V2-OPERATIONS.md)、[工程決策](analysis/V2-DESIGN.md)。保留原始頁與 v1.3.0 案例研究作歷史基準；下列舊版本紀錄適用其原驗收範圍。新版正式 ERP HOLD、人工時間 NOT RUN，未發布。

**以非 AI 的規則驅動自動化改善流程，讓人專注於審核、異常分析、風險控管與決策。**

以合成電信備品出入庫交易為情境，模擬 WMS（倉儲管理系統）與 ERP（企業資源規劃系統）沒有直接串接時的人工資料交接。使用 Excel VBA、Power Automate Desktop、Python 與 PowerShell，將規則明確的工作交由程式處理，不需 AI 模型、外部 AI API 或額外付費服務。這是個人實驗專案，並非企業正式 ERP 系統。

**流程改善研究（v1.3.0）**：開啟 [案例研究](public/case-study/index.html)，深入問題定義、方案選擇、合成效能量測與導入門禁。Cloudflare Pages 路徑為 `/case-study/`；既有首頁保留原驗收版本，未改動。研究文件： [問題](analysis/PROBLEM.md)、[流程](analysis/PROCESS.md)、[選型](analysis/DECISIONS.md)、[風險](analysis/RISK.md)、[結果](analysis/RESULTS.md)。一鍵重現：`Run-Benchmark.cmd` 或 `python -B benchmarks/benchmark.py`。

**Portfolio**: `public/index.html`（單檔、離線、RWD）。**Reproducible lab**: `lab/`。

## 為什麼要改善流程

| 模擬改善前 | 改善後的設計 | 人員的責任 |
|---|---|---|
| 人工整理及逐筆比對 | 清洗、驗證、去重與整批預檢 | 定義業務規則及檢查例外 |
| 重複查詢及輸入 ERP | 一致交易跳過、新交易依核准流程處理 | 審核批次與授權範圍 |
| 人工確認每筆結果 | 提交後重查、稽核紀錄、不確定結果 HOLD | 異常分析、確認結果後決定後續處理 |
| 反覆切換測試設定 | 一鍵隔離情境驗證及回歸測試 | 審查結果、修訂規則及驗收標準 |

核心不是把人工操作原封不動地搬到 RPA，而是先確認必要性、簡化流程，再自動化。這是業務流程改善（BPI）、規則驅動自動化、人工參與審核（HITL）與例外管理的實作方向。

## 人與系統的安全分工

本機批次流程 `workflow.py` 的 `prepare()` 產生待審核批次；`approve()` 驗證 READY 狀態及來源／佇列雜湊；`execute()` 檢查核准狀態、重新比對，遇衝突暫停。瀏覽器模擬亦提供核准操作。HOLD 不等於自動恢復或自動重送；應由人員釐清原因並依規則處置。

隔離 HTTP 情境測試 `automation.py` 的 `execute_batch()` 執行合成測試案例，不含上述人工核准關卡；不能把測試入口當作正式 ERP 提交工具。PAD 衝突驗收也不等於正式營運授權。本專案未驗證企業角色權限、正式 ERP 核准權限或正式上線。

## 衡量改善成效

後續可用相同批次及相同業務規則比較人工基準與自動化流程，分別記錄人工有效操作時間、端到端時間、人工介入次數、錯誤／重複交易與異常審核負擔。目前已有功能及合成程式效能量測證據（見案例研究），仍未量測實際節省工時或生產環境成效，不提供推估百分比。

## 工程決策
首次使用 Excel VBA 與 Power Automate Desktop 實機建立操作基準；發現重複測試與設定成本後，抽取共用 Python 驗證、HTTP 模擬、PowerShell / CMD 一鍵入口。將 PAD 操作與 Python 隔離測試分開驗收。以交易 ID 去重、六欄位比對、整批預檢、提交後重新查詢、未知狀態 HOLD 避免盲目提交。此設計不保證外部 ERP 的交易原子性。

| 證據 | 結果 | 範圍 |
|---|---|---|
| Python 回歸 | 37/37 | Linux 開發環境；含自動情境套件 |
| Windows 一鍵執行 | 16/16、unit regression PASS、exit 0 | 使用者終端機與 HTML 報告；隔離 HTTP 模擬 |
| PAD 實機 | 6/6 衝突防護，56 動作還原 | 本機合成 ERP；交易 ID 人工注入 |
| Excel VBA | 正常案例完成 | 使用者回報；非所有分支 |
| 正式 ERP | HOLD | 未連線、未核准 |

16 個情境與 37 個單元測試有覆蓋重疊，不能加總為 53 個獨立測試。Windows 終端機沒有單元測試數量，僅證明 unit regression PASS。未量測節省工時，不宣稱生產環境成效。

## 快速重現
Python 3.10+ 標準函式庫，無需額外套件。Windows 雙擊 `lab/Run-Automation.cmd`；跨平台：
```sh
cd lab
python -X utf8 verify.py
```
預設建立獨立報告目錄及合成 SQLite 帳本，採 localhost 動態連接埠，不連接正式 ERP 或既有 PAD。停止：Ctrl+C。報告輸出 `lab/reports/`，已列入 .gitignore。可直接開啟 `lab/index.html` 體驗既有瀏覽器模擬，與桌面 PAD 實機分開。

## GitHub / Cloudflare Pages
本 Repository 存放經篩選的原始碼與驗收摘要；Pages 只部署 `public/`。詳見 [部署說明](docs/DEPLOY.md)。不須手動維護兩份 HTML。

## English summary
A rule-based, non-AI WMS-to-ERP automation lab built around synthetic telecom spare-parts transactions. Its purpose is to improve business processes, reduce repetitive manual work and let people focus on review, exception handling, risk management and decisions. The local batch workflow separates preparation, approval and execution; isolated HTTP tests are not an approval mechanism. It demonstrates data validation, idempotency, fault injection, audit logging, desktop RPA and reproducible HTTP integration testing. The Windows one-click run reported 16/16 scenario passes. The original PAD workflow was exercised separately against a mock ERP; no production system was connected.

## 公開範圍
不附私人原始截圖、完整操作歷史、實際帳本 DB、環境路徑、執行識別碼、帳密或任何真實公司資料。公開範圍僅為本套件；需保留原始 v1.3.0 私人備份。來源、驗收範圍及匿名化方式見 [evidence/README.md](evidence/README.md)。

## 作品集頁面再驗證
選用 Node.js 執行 `node tests/portfolio-ui.cjs`，檢查篩選、CSV 匯出資料及複製指令邏輯。此測試使用最小 DOM 替代物，不代表實際瀏覽器畫面、剪貼簿及下載 API 驗收。開發環境缺少可啟動的 Chromium；已另取得使用者 Windows 瀏覽器實際驗收報告（見下節）。


## 實際瀏覽器自動驗收（v1.2.0）
Windows 雙擊 `Run-Browser-Check.cmd`，或從已有 Playwright 的 Python 環境執行 `python -X utf8 tests/browser_verify.py`。會自動找 Playwright 管理的 Chromium、既有 Chrome／Chromium／Edge（含 Windows 安裝位置），逐一嘗試實際啟動，不需重新錄製 PAD、不需 API Key、無付費服務、不自動下載瀏覽器或套件。若有自訂路徑，可指定 `--browser`；`--preflight` 只檢查啟動。Playwright 為選用的驗收相依套件，既有交易實驗仍只需標準函式庫。

自動檢查 1280×900、390×844、320×720 三種模擬視窗：水平溢出、導覽、四組篩選及其資料、手機表格捲動、CSV 完整內容與 BOM、實際剪貼簿、故障注入後文字選取、JavaScript 錯誤及外部請求。只提供合成資料的 localhost 靜態頁面，不連 ERP、不使用既有瀏覽器個人設定或帳號。輸出各尺寸截圖及 `reports/browser-*/browser-report.json`。報告與截圖留在本機，不自動上傳。

狀態：PASS / READY（退出碼 0；READY 僅代表前置檢查）、FAILED（1）、HOLD（2）。開發環境實測 HOLD，替代雲端瀏覽器本機連線遭拒。使用者提供 v1.2.0 Windows 實機瀏覽器報告，21/24 項通過，三種尺寸均僅剪貼簿比較失敗（6 張截圖另供私人審閱，未公開）。該報告的頁面 SHA-256 符合 v1.2.0 套件。瀏覽器模擬尺寸也不等於實體手機驗收。


### v1.2.1 剪貼簿回歸
原 v1.2.0 報告僅記錄 AssertionError，當時無法確證根因。以 LF／CRLF 差異重現原嚴格字串比對失敗，新判定只轉換 CRLF 為 LF，其他字元、空白、命令、行數及順序仍須完全相同。新增的診斷只記錄長度、換行統計與是否正規化，避免收集剪貼簿原文。7 項門禁及剪貼簿／CSV 單元測試通過（含錯字、空值、額外空白等負向案例），不等於新版本真實瀏覽器驗收。

另調整行動版主標題自然分段（不強制換行或縮小字級）、等待通知消失再截取驗收畫面。v1.2.1 Windows 實際瀏覽器回歸已完成。若日後需重現，可執行原有 `Run-Browser-Check.cmd` 即可；不需重新執行 PAD。


### 最終驗收證據（v1.2.1 verified；2026-12-19）

| 項目 | 結果 |
|---|---|
| Windows Chromium 1280×900 | 8/8 PASS |
| Windows Chromium 390×844 | 8/8 PASS |
| Windows Chromium 320×720 | 8/8 PASS |
| 合計 | 24/24 PASS；退出碼 0 |

使用者提供的 Windows 報告保存在 [evidence/windows-browser-v1.2.1.json](evidence/windows-browser-v1.2.1.json)。Python 3.13.1、Playwright 1.66.0、Chromium 160.0.8195.19。報告頁面 SHA-256 與套件內 public/index.html 完全相同。三個尺寸的剪貼簿原始文字長度 31／32，原始字串不同，CRLF/LF 正規化後內容完全一致，確認此輪換行差異。原 v1.2.0 的 21/24 失敗報告仍保留，未覆寫。

上述 v1.2.1 verified 封裝僅增補驗收證據及文件；後續 v1.3.0 保留該已驗收首頁及實驗核心，新增獨立案例研究頁面。驗收由使用者 Windows 執行，未由開發環境重新執行；手機尺寸為瀏覽器模擬，不是實體裝置驗收。未部署 GitHub／Cloudflare Pages，未連接正式 ERP，未量測工時節省。
