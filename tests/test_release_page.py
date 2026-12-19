"""Release page structural and evidence contract; no browser substitution."""
import hashlib,json,sys,unittest
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
import render_release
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
        for x in ('20/20','82/82','16/16','11/11','5/5','未驗證','不加總','未獨立確認'):self.assertIn(x,self.s)
        self.assertNotIn('__TABLE__',self.s)
    def test_links_and_local_only(self):
        self.assertEqual(self.p.h1,1);self.assertEqual(len(self.p.ids),len(set(self.p.ids)));self.assertFalse(self.p.external)
        for ref in self.p.links:
            if ref.startswith('#'):self.assertIn(ref[1:],self.p.ids)
            else:self.assertTrue((self.path.parent/ref).resolve().is_relative_to(ROOT/'public'));self.assertTrue((self.path.parent/ref).is_file(),ref)
    def test_historical_page_and_redirect(self):
        a=ROOT/'public/index.html';b=ROOT/'public/history/index.html'
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(),'d2b8eaca9348590bbfd2c4efe738bf5b9e0ccbe490aebc5079ed3f1c09d634fa')
        self.assertEqual((ROOT/'public/_redirects').read_text(encoding='utf-8'),'/ /release/ 302\n/index.html /history/ 302\n')
if __name__=='__main__':unittest.main()
