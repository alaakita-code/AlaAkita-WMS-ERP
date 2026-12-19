# 操作與驗證入口

Windows 雙擊 Run.cmd 可選擇操作；也可在專案根目錄執行 `scripts\Run.cmd <command>`。其他系統使用 `python -B scripts/run.py <command>`。選項與參數由各原始程式處理。

| 指令 | 用途 | 歷史入口名稱 |
|---|---|---|
| demo | 合成資料與復原示範 | Run-Demo.cmd |
| operator | 受控操作 | Run-Operator.cmd |
| verify | 完整核心與瀏覽器驗證 | Run-Verify.cmd / Run-Verify-v3.cmd |
| release | 作品頁獨立驗證 | Run-Release-Check.cmd |
| benchmark | 效能量測 | Run-Benchmark.cmd |
| browser-setup | 環境檢查與必要修復 | Run-Browser-Setup.cmd |
| browser-check | 原始展示瀏覽器驗證 | Run-Browser-Check.cmd |
| verify-v2 | 歷史 v2 驗證 | Run-Verify-v2.cmd |
| verify-v3-legacy | 歷史 v3 驗證 | Run-Verify-v3-legacy.cmd |

歷史 Windows 入口位於 windows/；重複 Run-Verify-v3.cmd 已合併，使用 Run-Verify.cmd 或 verify。歷史封存頁面仍可能顯示舊根目錄指令，請依上表轉換。 `--core-only` 不宣稱 UI 驗收；`--quick` 不代表完整效能驗收。
