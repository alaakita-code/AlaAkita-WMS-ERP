# 持續整合與發布驗收

本機核心驗收：`python -B scripts/verify_v3_1.py`。作品頁獨立門禁：`python -B scripts/verify_release.py`。

GitHub Actions 的 `.github/workflows/verify.yml` 為手動觸發工作流程：Windows／Linux 先進行完整核心驗收，再獨立驗收最新作品頁。未設定 push 自動觸發，避免非必要的重複驗證與額度使用。遠端 CI 以實際工作流程結果為準，不將樣板存在視為已通過。

作品頁局部更新時，使用本機作品頁門禁即可，不需要重跑交易流程。CI 不替代正式設備、ERP、業務授權及人工覆核。依帳號方案與免費額度自行決定是否執行，不啟用額外付費服務。
