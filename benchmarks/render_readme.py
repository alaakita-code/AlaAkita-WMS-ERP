"""Project README is a deterministic text projection of the exact public page."""
from html.parser import HTMLParser
from dataclasses import dataclass,field
from pathlib import Path

@dataclass
class Node:
    tag:str
    attrs:dict=field(default_factory=dict)
    children:list=field(default_factory=list)
    def text(self):
        return ''.join(c if isinstance(c,str) else c.text() for c in self.children).strip()
    def has(self,name):
        return name in self.attrs.get('class','').split()
    def nodes(self):
        return [c for c in self.children if isinstance(c,Node)]
    def find(self, cls):
        if self.has(cls):return self
        for c in self.nodes():
            found=c.find(cls)
            if found:return found
        return None

class Parse(HTMLParser):
    void={'meta','link','img','br','hr','input','source','area','wbr','col','embed','param','track','base'}
    def __init__(self):
        super().__init__();self.root=Node('root');self.stack=[self.root]
    def handle_starttag(self,tag,attrs):
        n=Node(tag,dict(attrs));self.stack[-1].children.append(n)
        if tag not in self.void:self.stack.append(n)
    def handle_endtag(self,tag):
        if self.stack[-1].tag==tag:self.stack.pop()
        else:raise ValueError('Unbalanced HTML: '+tag)
    def handle_data(self,data):
        self.stack[-1].children.append(data)

def children(n):
    return ''.join(c if isinstance(c,str) else markdown(c) for c in n.children)

def markdown(n):
    t=n.tag
    if n.has('track'):return ''
    if n.has('metrics'):
        lines=['| 驗收項目 | 結果 | 範圍 |','|---|---:|---|']
        for m in n.nodes():
            v,label,scope=m.nodes()
            lines.append(f'| {label.text()} | {v.text()} | {scope.text()} |')
        return '\n'.join(lines)+'\n\n'
    if n.has('samples'):
        lines=['| 合成來源 | 新增 | 改善前 | 改善後 |','|---:|---:|---:|---:|']
        for item in n.nodes():
            source,new,*_=item.nodes()
            labels=[x for x in item.nodes() if x.has('bar-label')]
            before,after=[x.nodes()[0].text() for x in labels]
            lines.append(f'| {source.text()} | {new.text()} | {before} | {after} |')
        return '\n'.join(lines)+'\n\n'
    if n.has('impact'):
        return '**'+n.nodes()[0].text()+' '+n.nodes()[1].text()+'**\n\n'
    if n.has('step'):
        bits=[]
        for c in n.children:
            if isinstance(c,str):
                if c.strip():bits.append(c.strip())
            elif not c.has('track') and c.text():bits.append(c.text())
        return '- '+' — '.join(bits)+'\n'
    if n.has('pill'):return n.text()+' · '
    if t in ('h1','h2','h3'):return '#'*int(t[1])+' '+n.text()+'\n\n'
    if t=='a':
        href=n.attrs['href']
        if '://' not in href and not href.startswith('#'):href='public/release/'+href
        return '['+n.text()+']('+href+')'
    if t in ('b','strong'):return '**'+children(n)+'**'
    if t=='p':return children(n).strip()+'\n\n'
    if t=='li':return '- '+children(n).strip()+'\n'
    if t=='ul':return children(n)+'\n'
    if t=='summary':return '<summary>'+n.text()+'</summary>\n\n'
    if t=='details':return '<details>\n'+children(n).strip()+'\n\n</details>\n\n'
    if t=='table':
        lines=[]
        for group in n.nodes():
            for row in group.nodes():
                cells=row.nodes();lines.append('| '+' | '.join(c.text() for c in cells)+' |')
                if cells[0].tag=='th':lines.append('|'+'---|'*len(cells))
        return '\n'.join(lines)+'\n\n'
    if t in ('div','section','aside','main'):
        v=children(n).strip()
        if v.endswith(' ·'):v=v[:-2]
        return v+'\n\n' if v else ''
    return children(n)

def render_readme(page):
    p=Parse();p.feed(page)
    body=next(x for x in p.root.nodes() if x.tag=='html')
    main=next(x for x in next(x for x in body.nodes() if x.tag=='body').nodes() if x.tag=='main')
    import re
    footer=next(x for x in next(x for x in body.nodes() if x.tag=='body').nodes() if x.tag=='footer')
    content=re.sub(r'\n{3,}','\n\n',markdown(main)).strip()
    # README-only navigation: project facts remain the page's projection.
    # A single entry pair replaces the redundant repository link at the end.
    content=content.replace('\n\n[GitHub 原始碼與技術文件](https://github.com/alaakita-code/AlaAkita-WMS-ERP)', '', 1)
    links='- [**GitHub｜原始碼與技術文件**](https://github.com/alaakita-code/AlaAkita-WMS-ERP?utm_source=chatgpt.com)\n- [**Cloudflare Pages｜線上作品展示**](https://alaakita-wms-erp.pages.dev/?utm_source=chatgpt.com)'
    intro,sep,remaining=content.partition('\n\n## ')
    assert sep, 'Missing project section'
    return intro+'\n\n'+links+sep+remaining+'\n\n'+footer.text()+'\n'
