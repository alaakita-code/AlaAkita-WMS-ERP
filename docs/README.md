# 專案結構與技術文件

| 路徑 | 用途 |
|---|---|
| [lab/](../lab/) | 合成 WMS–ERP 交易、核准、檢查點、復原、PAD 與 VBA |
| [scripts/](../scripts/) | 統一操作與驗證入口，歷史入口相容性對照 |
| [tests/](../tests/) | 瀏覽器、路徑、展示與結構回歸測試 |
| [benchmarks/](../benchmarks/) | 效能量測、獨立參考實作、展示產生器 |
| [docs/analysis/](analysis/) | 歷史需求、設計、風險、量測與驗收分析 |
| [evidence/](../evidence/) | 匿名化驗收與量測證據 |
| [public/](../public/) | 靜態作品；只有 public/release 用於正式展示 |
| `.github/workflows/` | 手動觸發的跨平台驗證工作流程 |

## 技術文件

- [快速開始](start.html)
- [操作與故障復原](START-V3.md)
- [環境檢查與修復](BROWSER-PREFLIGHT.md)
- [歷史 v2 操作](V2-OPERATIONS.md)
- [驗證工作流程](CI-V3.md)
- [部署與同步](DEPLOY.md)

根目錄 README 是作品摘要；AGENTS.md 是維護約束；CHANGELOG.md 與 VERSION 是版本紀錄。歷史展示內容保持原樣，舊指令請參考 [入口對照](../scripts/README.md)。本機 reports、資料庫與虛擬環境不納入公開版本。
