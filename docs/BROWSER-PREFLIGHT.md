# 環境預檢與瀏覽器修復（v3.0.1）

## 如何使用
- Windows：雙擊 Run-Verify.cmd（Run-Verify-v3.cmd 同樣使用新版門禁；舊入口 Run-Verify-v3-legacy.cmd 僅供歷史重現）；Linux/macOS：python -B verify_v3_1.py。
- 只有環境檢查與必要安裝：Run-Browser-Setup.cmd，或 python -B browser_preflight.py。
- 預設先沿用能啟動的 Chrome、Chromium、Edge 或 Playwright 管理的 Chromium；無可用者才安裝。安裝需要能連線至官方下載來源、足夠空間與使用者寫入權限。無額外付費服務、API Key 或系統管理員操作。
- --offline 完全禁止安裝；--retry-browser 僅在下載權限／網路已改善時授權重新嘗試。--core-only 僅完成非瀏覽器要求的核心回歸；舊版測試可能仍探測既有瀏覽器，但不下載、不宣稱瀏覽器驗收。
- Python 3.10+、可正常啟動的 Node.js 為必要前置條件；本輪兩者已存在，不重裝。缺少時需先由設備管理者提供可信執行環境。完整驗收先檢查 RAM 與磁碟。安裝前保守預留 1 GiB 於專案及瀏覽器快取所在磁碟（非精確下載大小、非廠商規格）。
- 缺 Playwright 時在專案 .venv-browser 建立隔離環境，安裝已量測版本 1.62.0，不更動全域 Python。Chromium 使用 Playwright 正常下載及快取；不覆寫使用者的既有瀏覽器設定。機制以 Python 版本配合當前 Playwright 環境，不自動重裝已可用版本。
- 每個安裝步驟有限時；單次 Chromium 命令可能含 Playwright 自身重試。成功後必須啟動並驗證頁面 DOM 與 JavaScript，不能只查安裝結束碼。
- 若官方下載回傳明確 403 拒絕，記錄於本機 .browser-state；下次先重新探測實際瀏覽器，再阻止相同專案盲目下載。不同解壓資料夾或新機器不繼承這個本機狀態；標準 Playwright 快取若保留則可共用。不要將本機狀態提交 GitHub。
- 完整驗收要求所有歷史瀏覽器頁、執行報告及公開 v3 頁均通過；任一 HOLD 不可取得 full VERIFIED。報告位置 reports/verify-v3.1-*/verification.json，完整原始日誌留本機。

## 實際發現
本次 Linux 開發環境有 Python、Node.js、Playwright 1.62.0，Chromium 指令存在但核心執行檔缺失。實際官方下載命令回傳 HTTP 403（環境禁止此下載網址）；停止重複嘗試，不更改網路安全限制，不改系統套件庫。必須由此環境管理者提供可啟動瀏覽器或允許官方下載，方可完成實際瀏覽器驗收。Windows 已有瀏覽器者不必重裝。GitHub Actions 提供獨立 Windows/Linux 手動驗收方案，未執行，須先確認免費額度和授權。正式 ERP、PAD 實機與實體手機均不由此替代。

## 環境前置門禁
READY：實際瀏覽器啟動且最小頁面檢查通過；HOLD：缺元件、資源不足、安裝遭拒、執行失敗；FAILED：驗收規格未滿足。不能用模擬測試冒充實際瀏覽器啟動。
