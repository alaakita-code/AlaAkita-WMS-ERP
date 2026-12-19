"""Static semantic checks, not a browser viewport verification."""
import argparse,json
from html.parser import HTMLParser
from pathlib import Path
class Page(HTMLParser):
    def __init__(self):super().__init__();self.count={};self.links=[];self.ids=set();self.duplicate=False
    def handle_starttag(self,t,attrs):
        a=dict(attrs);self.count[t]=self.count.get(t,0)+1
        if 'id' in a:
            if a['id'] in self.ids:self.duplicate=True
            self.ids.add(a['id'])
        if t=='a':self.links.append(a.get('href',''))
        if t in ('script','iframe','img','link','form'):raise AssertionError('unexpected external/interactive resource')
def check(page,recovery,mutation,comparison):
    text=page.read_text(encoding='utf-8');p=Page();p.feed(text)
    assert p.count.get('h1')==1 and p.count.get('details')==5 and p.count.get('table')==4
    assert not p.duplicate
    for link in p.links:
        if link.startswith('#'):assert link[1:] in p.ids
        else:assert not link.startswith(('http:','https:','//')) and (page.parent/link).is_file()
    for r in recovery['cases']:assert r['case'] in text
    for r in mutation['records']:assert r['id'] in text
    assert f'{len(recovery["cases"])}/{len(recovery["cases"])}' in text
    assert f'{mutation["killed"]}/{mutation["total"]}' in text
    assert f'{comparison["samples"][-1]["median_execute_seconds"]["after"]:.4f}' in text
    for required in ('未實測','不是','預算','HOLD','KILLED'):assert required in text
    assert '__RECOVERY__' not in text and '__N__' not in text
    print('PASS | offline structure, links, evidence and scope labels')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('page',type=Path);p.add_argument('recovery',type=Path);p.add_argument('mutation',type=Path);p.add_argument('comparison',type=Path);a=p.parse_args()
    check(a.page,json.loads(a.recovery.read_text(encoding='utf-8')),json.loads(a.mutation.read_text(encoding='utf-8')),json.loads(a.comparison.read_text(encoding='utf-8')))
