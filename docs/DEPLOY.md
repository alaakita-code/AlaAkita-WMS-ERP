# v3.0.2 發布候選版

1. 解壓縮發布 ZIP 至獨立資料夾，不覆寫原本工作專案。
2. 雙擊 Run-Release-Check.cmd：只驗收最新公開頁（320、390、1280 寬度）、導航、表格、下載、歷史頁連結，不會重跑已通過的交易流程，不安裝任何套件。HOLD／FAILED 先看該次報告；不發布。
3. GitHub Repository 由帳號持有人建立或授權指定 Repository，使用全新歷史，只匯入本套件，不推送舊的私人 Git 歷史。
4. Cloudflare Pages 選擇 Git 整合，僅授權該 Repository；main，Framework preset None，Build command 留空，Build output directory public。
5. 公開首頁 / 轉址至 /release/；前期首頁在 /history/。只部署 public/。轉址規則依 Cloudflare Pages 官方 _redirects 說明，線上仍待驗證。
6. 線上查核根路徑、/release/、匿名 JSON、歷史頁及行動版呈現，確認真實部署內容；只有線上成功後才可宣稱發布完成。

帳號首次授權及 Repository 權限需持有人介入。無 API Key、無付費服務，不使用自動付費工作流程。

# GitHub → Cloudflare Pages
此部署只公開已清理的作品集資料，不需要將完整私人 ZIP 上傳。

1. 建立 GitHub Repository `AlaAkita-WMS-ERP`，將本套件內容置於根目錄。首次提交前確認檔案清單以及 `.gitignore`。公開 Repository 所有版本歷史均可能被讀取；不要把舊的私人專案 Git 歷史推送進去。
2. 在 Cloudflare Dashboard 的 Workers & Pages 建立 Pages 專案，選擇 Git 整合，授權僅此 Repository。
3. Production branch: `main`；Framework preset: None；Build command: 留空；Root directory: Repository 根目錄；Build output directory: `public`。
4. 儲存部署，檢查首頁及行動裝置版面。後續只更新 GitHub 的 main 分支，Pages 自動部署，不要另外手動上傳 HTML。
5. 若發現隱私問題，先停止公開及自動部署，移除敏感資料並處理歷史；僅刪除最新版不代表歷史內容已消失。

GitHub Pages 可選用，但不必同時啟用。Cloudflare 只提供靜態展示，Python、Excel、PAD、SQLite 保留本機執行。無需自行建立 API Key，首次 Git 與 Cloudflare 的帳號授權仍需使用者操作；不得授予全部 Repository 權限。免費方案範圍內不需付費，不啟用 Workers 或其他付費選項。
官方說明：
- https://developers.cloudflare.com/pages/configuration/git-integration/
- https://developers.cloudflare.com/pages/get-started/git-integration/

流程改善研究 v1.3.0：`/case-study/` 為獨立研究頁；原 `/index.html` 保留既有驗收基準。新頁尚未完成實際瀏覽器驗收，建議先審閱再部署。

新版研究頁：Cloudflare Pages 路徑 `/v2/`；舊首頁仍為歷史驗收證據。僅部署 public/，不得部署 reports、實際 DB 或其他私密資料。本次不部署。

新版研究頁 /v3/；僅部署 public/。遠端 CI 樣板為手動觸發，未啟用、不部署。
