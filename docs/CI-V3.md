# 持續整合

GitHub Actions 提供手動觸發的 Windows／Linux 驗收工作流程樣板 .github/workflows/verify.yml；不會在 push 後自動觸發，也不部署。使用者先確認帳號方案、免費額度、公私有儲存庫與安全政策，再決定是否啟用，禁止因專案產生額外付費。現階段遠端 CI NOT RUN。本機 verify_v3.py 已是相同驗收入口；CI 不會替代真實設備與人員核准。

更新：v3.0.1 的現行樣板先準備 Python 3.12 與 Node.js 22，使用 verify_v3_1.py 做實際瀏覽器前置檢查、有限修復與嚴格驗收。仍為手動觸發，遠端 NOT RUN。
