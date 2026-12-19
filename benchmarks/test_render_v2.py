import unittest,json
from html.parser import HTMLParser
from pathlib import Path
import render_v2 as r
class Page(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.tr=0;self.external=[]
    def handle_starttag(self,t,attrs):
        d=dict(attrs)
        if t=='a':self.links.append(d.get('href',''))
        if t=='tr':self.tr+=1
        if t in ('img','script','link','iframe') and any(v.startswith(('http:','https:','//')) for k,v in attrs if k in ('src','href')):self.external.append(t)
class TestV2(unittest.TestCase):
    def test_archive_link_and_render(self):
        p=r.ROOT/'public/v2/index.html';s=p.read_text(encoding='utf-8')
        self.assertEqual(s,r.render());z=Page();z.feed(s)
        self.assertEqual(z.tr,4);self.assertFalse(z.external)
        for link in z.links:self.assertTrue((p.parent/link).is_file())
        for token in ('HOLD','NOT RUN','Observe','非節省人工工時'):self.assertIn(token,s)
if __name__=='__main__':unittest.main()
