"""Render the static case study from the archived benchmark evidence; no external dependencies."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def render():
    d = json.loads((ROOT/'evidence/benchmark-v1.3.0.json').read_text(encoding='utf-8'))
    if d['status'] != 'PASS' or d['exit_code'] != 0:
        raise ValueError('Refusing to publish a successful benchmark from failed evidence')
    rows=[]; stages=[]
    for sample in d['samples']:
        n=sample['source_rows']; c=sample['classify']; w=sample['workflow']; assert w['status']=='PASS'
        scan=c['scan']['median_wall_seconds']*1000
        index=c['indexed']['median_wall_seconds']*1000
        rows.append(f'<tr><td>{n:,}</td><td>{sample["history_rows"]:,}</td><td>{scan:.3f}</td><td>{index:.3f}</td><td>{scan/index:.2f}×</td></tr>')
        stages.append(f'<tr><td>{n:,}</td><td>{w["new_transactions"]:,}</td><td>{w["prepare"]["wall_seconds"]:.4f}</td><td>{w["simulated_approve"]["wall_seconds"]:.4f}</td><td>{w["execute"]["wall_seconds"]:.4f}</td><td>{w["measured_phase_wall_seconds"]:.4f}</td></tr>')
    largest=d['samples'][-1]['workflow']
    share=100*largest['execute']['wall_seconds']/largest['measured_phase_wall_seconds']
    page='''<!doctype html>
<html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WMS–ERP 流程改善研究｜AlaAkita</title>
<style>
:root{color-scheme:light;--ink:#25282a;--blue:#2455a4;--muted:#626865;--line:#d9dcd8;--paper:#f4f5f1}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,"Noto Sans TC",sans-serif}header{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);z-index:3}nav{max-width:1120px;margin:auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding:12px 20px}nav strong{font-size:22px;letter-spacing:-1px}nav strong span{color:var(--blue)}a{color:var(--blue);text-underline-offset:4px}main,footer{max-width:1120px;margin:auto;padding:24px 20px}h1{font-size:clamp(30px,5vw,52px);line-height:1.2;margin:12px 0 20px;letter-spacing:-.03em}h2{font-size:25px;line-height:1.3;margin:36px 0 16px}h3{font-size:18px;margin:0 0 8px}p{margin:8px 0 16px}section{scroll-margin-top:85px}.lead{font-size:21px;color:var(--blue);font-weight:700}.panel{background:white;border:1px solid var(--line);border-radius:13px;padding:20px;min-width:0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.flow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:12px 0}.flow span{background:#f0f3f8;padding:8px 10px;border-radius:6px}.flow b{color:var(--blue)}.table-wrap{overflow-x:auto;max-width:100%;border:1px solid var(--line);border-radius:10px;background:white}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}caption{text-align:left;padding:12px;font-weight:700;background:#fff}th,td{padding:12px 14px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{background:#e9ece8}tr:last-child td{border-bottom:0}.note{color:var(--muted);font-size:14px}.finding{border-left:4px solid var(--blue);padding:12px 16px;background:#fff;margin:16px 0}.ok{color:#186650;font-weight:700}ul{padding-left:22px}.options{display:grid;gap:10px;grid-template-columns:repeat(3,minmax(0,1fr))}footer{border-top:1px solid var(--line);text-align:center;color:var(--muted);font-size:14px}a:focus-visible,.table-wrap:focus-visible{outline:3px solid var(--blue);outline-offset:3px}@media(max-width:700px){.grid,.options{grid-template-columns:1fr}main,footer{padding:16px}nav{padding:10px 16px}h2{margin-top:28px}.panel{padding:16px}}
</style></head><body>
<header><nav aria-label="導覽"><strong>Ala<span>Akita</span></strong><a href="../index.html">原始實驗與驗收證據</a></nav></header>
<main><h1>WMS–ERP 流程改善研究</h1><p class="lead">先消除不必要的工作，再自動化。</p>
<p>以合成電信備品出入庫交易為案例，評估無直接整合時的資料交接方式。目標不是以 AI 或 RPA 取代人員，而是降低可消除的重複操作、保留核准與例外處理，並以一致的測試驗證交易結果。</p>
<div class="panel"><h3>研究範圍</h3><p>個人本機實驗；未訪查真實企業，未連接正式 ERP，未量測人工工時或庫存、財務入帳成效。</p><p class="ok">合成基準測試：PASS（Linux）</p><p>正式導入：HOLD；效能門檻：Observe（僅觀察）。</p></div>
<section id="process"><h2>流程改善與權責</h2><div class="grid">
<div class="panel"><h3>改善前（假設情境）</h3><div class="flow"><span>匯出</span><b>→</b><span>整理</span><b>→</b><span>逐筆查詢及輸入</span><b>→</b><span>手動確認</span></div><p>需先確認現場是否已有原生匯入或 API，避免重建既有功能。</p></div>
<div class="panel"><h3>改善後（本機設計）</h3><div class="flow"><span>驗證與去重</span><b>→</b><span>整批預檢</span><b>→</b><span>人工核准</span><b>→</b><span>執行及稽核</span></div><p>同 ID 一致則跳過；衝突或未知狀態停止寫入，人工釐清。</p></div>
<div class="panel"><h3>系統負責</h3><ul><li>標準化欄位與資料比對</li><li>核准雜湊驗證、重新比對及執行</li><li>checkpoint、稽核與自動回歸</li></ul></div>
<div class="panel"><h3>人員負責</h3><ul><li>確認業務規則、核准及授權</li><li>例外決策、恢復與風險管控</li><li>量測現場成效、審查證據並改善</li></ul></div></div></section>
<section id="options"><h2>方案選擇</h2><p>優先確認是否能取消重複交接；若不能，再依授權、介面、維護成本及風險選擇，不以技術新舊決定。</p>
<div class="options"><div class="panel"><h3>受控人工</h3><p>量少或規則不成熟時保留。人工基準尚未量測。</p></div><div class="panel"><h3>ERP 原生匯入</h3><p>確認批次錯誤回報、權限及核准，優先評估；正式能力未知。</p></div><div class="panel"><h3>正式 API</h3><p>確認交易契約、去重及查詢能力；僅有 HTTP 模擬證據。</p></div><div class="panel"><h3>Python ETL</h3><p>本研究選擇的結構化資料準備及本機模擬路徑。</p></div><div class="panel"><h3>PAD RPA</h3><p>原生匯入/API 不可行時的替代方案；考量 UI 改版成本。</p></div><div class="panel"><h3>AI</h3><p>明確規則無需推論；本情境不採用。</p></div></div></section>
<section id="measure"><h2>同資料、同規則的量測</h2><p>合成來源固定 70% 可新增、20% 歷史重複、10% 批次重複；非企業實際比例。Python 3.12.16／Linux，使用相同輸入、獨立預期標籤及佇列驗證結果。</p>
<div class="table-wrap" tabindex="0" role="region" aria-label="分類比較表"><table><caption>逐列掃描與索引比對（各 5 次，中位數）</caption><thead><tr><th scope="col">來源筆數</th><th scope="col">歷史筆數</th><th scope="col">掃描 ms</th><th scope="col">索引 ms</th><th scope="col">耗時比</th></tr></thead><tbody>__CLASSIFY__</tbody></table></div>
<p class="note">兩種分類方式均符合獨立預期結果。掃描為參考演算法，非人工操作。耗時比為掃描／索引，僅代表分類程式，非人力效益。</p>
<div class="table-wrap" tabindex="0" role="region" aria-label="批次階段量測表"><table><caption>現有本機批次（每規模 1 次；秒）</caption><thead><tr><th scope="col">來源</th><th scope="col">新增</th><th scope="col">準備</th><th scope="col">模擬核准</th><th scope="col">執行</th><th scope="col">階段合計</th></tr></thead><tbody>__STAGES__</tbody></table></div>
<p class="note">初始化、報告及驗證分開計時；模擬核准是程式呼叫，未納入人工審核或等待。各階段一次量測，尚非效能 SLA。</p>
<div class="finding"><strong>下一步：先剖析交易執行。</strong> 1,000 筆來源中，交易執行約占上述三階段時間 __SHARE__%。不先調低安全檢查。應確認重複查詢、完整帳本重新比對與交易提交成本，再做最小可逆改善。</div></section>
<section id="risk"><h2>正確性與安全驗證</h2><div class="grid"><div class="panel"><h3>本輪驗證</h3><ul><li>三種規模：分類、核准、帳本與 replay 一致</li><li>未核准寫入遭拒</li><li>衝突及非法數量整批 HOLD</li><li>中斷續跑、停用與恢復</li></ul></div><div class="panel"><h3>待確認</h3><ul><li>正式 ERP 權限與交易契約</li><li>現場人工時間、等待、例外率及重工</li><li>真實帳本對帳、維護成本及通知機制</li><li>本研究新頁面的實際瀏覽器驗收：NOT RUN</li></ul></div></div></section>
<section id="next"><h2>導入建議</h2><div class="panel"><ol><li>先訪查並確認原生匯入或 API，制定資料契約與權責。</li><li>相同樣本量測人工有效操作時間、等待、介入及重工；保留人工核准成本。</li><li>以現有合成基準剖析交易執行，保持去重、核准及恢復門禁。</li><li>受控試行，確認正確性、最低權限、停止及回復能力，再由人決定是否導入。</li></ol><p>驗證方式與原始 JSON／CSV：專案內 <code>benchmarks/</code>、<code>evidence/</code>、<code>analysis/</code>。原實驗頁面保留既有 Windows 驗收證據。</p></div></section></main>
<footer>WMS–ERP 流程改善研究 v1.3.0<br>AlaAkita · 個人實驗專案</footer></body></html>'''
    return page.replace('__CLASSIFY__',''.join(rows)).replace('__STAGES__',''.join(stages)).replace('__SHARE__',f'{share:.1f}')
if __name__=='__main__':
    (ROOT/'public/case-study').mkdir(exist_ok=True)
    (ROOT/'public/case-study/index.html').write_text(render(),encoding='utf-8')
