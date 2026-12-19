# 作品發布

僅將作品展示頁發布至 Cloudflare Pages，Python、PAD、Excel 與 SQLite 實驗仍在本機執行。技術證據、完整原始碼及歷史研究頁留在 GitHub，不部署至展示網站。

## 發布門禁

- 以 `python -B scripts/verify_release.py`（Windows 同等入口 `scripts/Run.cmd release`）驗收公開頁、證據、導覽、下載及三種視窗尺寸。
- README 與作品頁由同一份證據及頁面來源產生；同步檢查通過才更新 main。原始交易核心未變更時，不需要再次手動執行 PAD 或重跑整套交易驗收。
- FAIL 或 HOLD 不發布；原始報告留本機 reports/。不得將歷史版本 PASS 當成新版驗收。

## Cloudflare Pages Git 整合

| 設定 | 值 |
|---|---|
| Repository | alaakita-code/AlaAkita-WMS-ERP |
| Production branch | main |
| Framework preset | None |
| Build command | 留空 |
| Root directory | Repository 根目錄 |
| Build output directory | public/release |

僅授權指定 Repository。網站根路徑直接提供 index.html，驗收與量測 JSON 同目錄。歷史頁不在部署範圍內，原有 public/_redirects 僅保留歷史配置。

第一次部署後確認首頁、兩份 JSON 下載、三尺寸版面及 GitHub 連結。GitHub 後續 main 更新由 Pages Git 整合同步。帳號授權需持有人操作；不得啟用付費服務或要求 API Key。

官方文件：https://developers.cloudflare.com/pages/configuration/git-integration/
