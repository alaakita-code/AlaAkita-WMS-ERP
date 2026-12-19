"""Release page structural and evidence contract; no browser substitution."""
import hashlib,json,sys,unittest
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
import render_release
from render_readme import render_readme
class Page(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.links=[];self.h1=0;self.rows=0;self.external=[]
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if t=='a':self.links.append(a.get('href',''))
        if t=='h1':self.h1+=1
        if t=='tr':self.rows+=1
        if t in ('script','iframe','img','link','form'):self.external.append(t)
class Release(unittest.TestCase):
    def setUp(self):
        self.path=ROOT/'public/release/index.html';self.s=self.path.read_text(encoding='utf-8')
        self.p=Page();self.p.feed(self.s)
    def test_generated(self):
        self.assertEqual(self.s,render_release.render())
    def test_evidence(self):
        r=json.loads((self.path.parent/'verification.json').read_text(encoding='utf-8'))
        self.assertEqual((self.path.parent/'verification.json').read_bytes(),(ROOT/'evidence/windows-v3.0.2-verification.json').read_bytes())
        self.assertEqual((r['scope'],r['status'],r['browser'],r['exit_code']),('Full local synthetic lab; no production ERP, physical device, or operational human-time acceptance','VERIFIED','PASS',0))
        self.assertEqual(len(r['checks']),20)
        self.assertEqual(self.p.rows,21)
        self.assertTrue(all(c['status']=='PASS' and c['exit_code']==0 for c in r['checks']))
        for x in ('20/20','82/82','16/16','11/11','5/5','24/24','9/9','6/6','99.20','12.60','0.10','未驗證','不加總','未獨立確認'):self.assertIn(x,self.s)
        self.assertNotIn('__TABLE__',self.s)
    def test_links_and_local_only(self):
        self.assertEqual(self.p.h1,1);self.assertEqual(len(self.p.ids),len(set(self.p.ids)));self.assertFalse(self.p.external)
        for ref in self.p.links:
            if ref.startswith('#'):self.assertIn(ref[1:],self.p.ids)
            elif ref=='https://github.com/alaakita-code/AlaAkita-WMS-ERP':pass
            else:self.assertTrue((self.path.parent/ref).resolve().is_relative_to(self.path.parent));self.assertTrue((self.path.parent/ref).is_file(),ref)
    def test_readme_sync(self):
        readme=(ROOT/'README.md').read_text(encoding='utf-8')
        self.assertEqual(readme,render_readme(self.s))
        for x in ('99.20%','12.60 秒 → 0.10 秒','20/20','6/6','v3.0.3'):
            self.assertIn(x,readme)
        for link in ('- [**GitHub｜原始碼與技術文件**](https://github.com/alaakita-code/AlaAkita-WMS-ERP?utm_source=chatgpt.com)', '- [**Cloudflare Pages｜線上作品展示**](https://alaakita-wms-erp.pages.dev/?utm_source=chatgpt.com)'):
            self.assertEqual(readme.count(link), 1)
            self.assertIn(link,readme.split('## 設計重點',1)[0])
        # An altered display number changes its deterministic README projection.
        self.assertNotEqual(readme,render_readme(self.s.replace('99.20%','98.00%')))
    def test_public_scope(self):
        self.assertEqual({'index.html','verification.json','project-evidence.json'},{p.name for p in self.path.parent.iterdir()})
        for x in ('TEST_TX_MISMATCH','Chromium','修復次數','Run-Verify.cmd','FAILED','使用者提供','履歷','exit 0','../history','../v3/','../v2/'):
            self.assertNotIn(x,self.s)
        for x in ('workflow.prepare()','workflow.execute()','review.decide()','job.check_result()','planning.evaluate()','各方法三次','不是人工流程耗時','原始 PAD 流程匯出檔未納入'):
            self.assertIn(x,self.s)
        self.assertIn('public/release',(ROOT/'docs/DEPLOY.md').read_text(encoding='utf-8'))
        self.assertIn('verify_release.py',(ROOT/'.github/workflows/verify.yml').read_text(encoding='utf-8'))
    def test_project_evidence(self):
        b=(self.path.parent/'project-evidence.json').read_bytes()
        self.assertEqual(b,render_release.evidence_bytes())
        e=json.loads(b)
        self.assertEqual(e['portfolio_version'],'3.0.3')
        self.assertEqual(e['core_acceptance_version'],'3.0.2')
        self.assertEqual(e['windows']['total'],20)
        self.assertEqual(e['recovery']['duplicate_posted'],0)
        self.assertEqual(e['recovery']['before_pause'],1)
        self.assertEqual(e['recovery']['final'],3)
        self.assertEqual(e['mutation']['detected'],9)
        self.assertEqual(len(e['pad']['cases']),6)
        self.assertEqual({c['field'] for c in e['pad']['cases']},{'transaction_id','date','site','sku','direction','quantity'})
        self.assertEqual(e['pad']['original_flow_export'],'NOT PROVIDED')
        x=e['performance']['samples'][-1]
        self.assertEqual((x['source_rows'],x['new_rows']),(1000,700))
        self.assertAlmostEqual(x['before_seconds'],12.601719381)
        self.assertAlmostEqual(x['after_seconds'],0.101018104)
        self.assertAlmostEqual(100*(1-x['after_seconds']/x['before_seconds']),99.198378,places=5)
    def test_historical_page_and_redirect(self):
        a=ROOT/'public/index.html';b=ROOT/'public/history/index.html'
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(),'d2b8eaca9348590bbfd2c4efe738bf5b9e0ccbe490aebc5079ed3f1c09d634fa')
        self.assertEqual((ROOT/'public/_redirects').read_text(encoding='utf-8'),'/ /release/ 302\n/index.html /history/ 302\n')
if __name__=='__main__':unittest.main()
