# 可重現改善成效實驗

標準 Python 3.10+，零網路、零新增依賴。從專案根目錄執行：

```sh
python -B -m unittest discover -s benchmarks -p "test_*.py" -v
python -B benchmarks/benchmark.py
```

輸出本機獨立 `reports/benchmark-*/`，包含 JSON、CSV、合成輸入及預期判定。Windows 可使用 `scripts/Run.cmd benchmark`。Ctrl+C 停止。所有測試只在新建暫存 SQLite 帳本執行；不會呼叫正式 ERP、PAD 或網路。

- 10、100、1,000 筆來源；歷史為來源筆數兩倍；70% READY、20% HISTORY_DUPLICATE、10% BATCH_DUPLICATE，固定排列及來源雜湊。合成比例是測試設計，非企業實際分布。
- 比較不建立索引的逐列掃描參考實作與既有 pipeline.classify；兩者都需對照獨立生成標籤、佇列及所有欄位。每個尺寸各 5 次、相同資料、交錯順序；計時不含 oracle 比對。計算中位數，不據此推論人力。
- 既有 workflow 的 prepare、approve（模擬呼叫）、execute 測量一次，各階段有 wall/CPU 秒數；初始化、報告、重跑、驗證分開。每個尺寸都以獨立帳本測量。失敗保留紀錄，停止後續案例。RSS 若可取得為整個程序歷史峰值，不是各階段 RAM。
- 獨立負向案例：同 ID 衝突、數量非法、未核准、模擬中斷續跑與停用。測試只適用本機帳本，不聲稱正式 ERP 交易完整性。
- 人工時間、審核等待、真實例外率、正式 ERP 效能與維護成本 NOT RUN；不計算人力節省比例。沒有受控現場基準，不能說某方案整體比較快。

案例研究頁可由 `python -B benchmarks/render_study.py` 依封存證據重建。新頁實際瀏覽器驗收入口：`python -B tests/study_browser_verify.py`，自動偵測既有 Chromium 系瀏覽器，三種尺寸；不需重新錄製 PAD。開發環境無可啟動瀏覽器，HOLD（退出碼 2），不宣稱新頁通過實際瀏覽器。
