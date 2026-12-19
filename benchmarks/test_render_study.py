import unittest
from html.parser import HTMLParser
from pathlib import Path
import render_study
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.ids=[]; self.tables=0; self.external=[]
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=='a':self.links.append(a.get('href',''))
        if 'id' in a:self.ids.append(a['id'])
        if t=='table':self.tables+=1
        if t in ('script','img','link','iframe','source'):
            self.external.extend(v for k,v in attrs if k in ('href','src') and v.startswith(('http:','https:','//')))
class CaseStudyTests(unittest.TestCase):
    def test_generated_page_matches_evidence(self):
        file=render_study.ROOT/'public/case-study/index.html'
        self.assertEqual(file.read_text(encoding='utf-8'),render_study.render())
        self.assertNotIn('__CLASSIFY__',file.read_text(encoding='utf-8'))
        self.assertNotIn('__STAGES__',file.read_text(encoding='utf-8'))
    def test_structure_and_links(self):
        file=render_study.ROOT/'public/case-study/index.html'
        p=Page(); p.feed(file.read_text(encoding='utf-8'))
        self.assertEqual(p.tables,2)
        self.assertEqual(len(set(p.ids)),len(p.ids))
        self.assertFalse(p.external)
        for link in p.links:
            self.assertTrue((file.parent/link).is_file(),link)
    def test_scope(self):
        s=render_study.render()
        for token in ('NOT RUN','Observe','HOLD','未量測人工工時','程式呼叫'):
            self.assertIn(token,s)
if __name__=='__main__':unittest.main()
