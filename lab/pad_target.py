"""Loopback-only PAD practice target; never connects to a real ERP."""
import argparse,html,json,sqlite3,sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import parse_qs,urlsplit
from excel_bridge import check_packet,digest
from pipeline import HEADER,validate
from contextlib import contextmanager
@contextmanager
def connected(db):
    c=sqlite3.connect(db)
    try:
        yield c
        c.commit()
    except BaseException:
        c.rollback();raise
    finally:c.close()
class Practice:
    def __init__(self,db,packet):
        self.db=db;self.data=check_packet(packet);self.hash=packet['sha256']
        self.queue={r[0]:tuple(r) for r in self.data['queue']}
        with connected(db) as c:
            c.execute('CREATE TABLE IF NOT EXISTS meta (sha TEXT PRIMARY KEY)')
            c.execute('CREATE TABLE IF NOT EXISTS ledger (transaction_id TEXT PRIMARY KEY,date TEXT,site TEXT,sku TEXT,direction TEXT,quantity TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,event TEXT,id TEXT)')
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT sha FROM meta').fetchall()
            if not r:
                if c.execute('SELECT count(*) FROM ledger').fetchone()[0]:raise ValueError('帳本非空白')
                c.execute('INSERT INTO meta VALUES(?)',(self.hash,))
                c.executemany('INSERT INTO ledger VALUES(?,?,?,?,?,?)',self.data['history'])
            elif r!=[(self.hash,)]:raise ValueError('批次封包與現有帳本不同，請建立新資料庫')
    def rows(self):
        with connected(self.db) as c:return [list(r) for r in c.execute('SELECT * FROM ledger ORDER BY date,transaction_id')]
    def lookup(self,i):
        with connected(self.db) as c:
            r=c.execute('SELECT * FROM ledger WHERE transaction_id=?',(i,)).fetchone()
        return r
    def submit(self,r):
        if not validate(r) or self.queue.get(r[0])!=tuple(r):return 'HOLD'
        with connected(self.db) as c:
            c.execute('BEGIN IMMEDIATE')
            old=c.execute('SELECT * FROM ledger WHERE transaction_id=?',(r[0],)).fetchone()
            if old is not None:
                event='ALREADY_PRESENT' if old==tuple(r) else 'HOLD'
            else:
                c.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',r);event='POSTED'
            c.execute('INSERT INTO audit(event,id) VALUES(?,?)',(event,r[0]))
            return event
def page(practice,status='',selected=None):
    esc=html.escape
    row=selected or ['']*6
    fields=''.join(f'<label>{esc(k)}<input id="erp-{k}" name="{k}" value="{esc(str(v),quote=True)}" required autocomplete="off"></label>' for k,v in zip(HEADER,row))
    table=''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in r)+'</tr>' for r in practice.rows())
    headers=''.join('<th>'+esc(k)+'</th>' for k in HEADER)
    return f'''<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AlaAkita ERP 模擬交易</title><style>body{{font:16px system-ui,sans-serif;background:#f6f6f4;color:#26292c;margin:0}}main{{max-width:1000px;margin:auto;padding:24px 16px}}h1{{font-size:clamp(26px,4vw,38px);margin-top:0}}section{{background:white;border:1px solid #ddd;border-radius:12px;padding:18px;margin:16px 0}}label{{display:flex;flex-direction:column;gap:6px;min-width:0}}input,button{{font:inherit;padding:12px;border:1px solid #999;border-radius:8px;min-width:0;box-sizing:border-box}}button{{background:#225cbc;color:white;cursor:pointer}}.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}.scroll{{overflow:auto}}table{{border-collapse:collapse;white-space:nowrap}}td,th{{padding:10px;border-bottom:1px solid #ddd}}#erp-status{{padding:12px;background:#eef4ff;overflow-wrap:anywhere}}@media(max-width:550px){{.grid{{grid-template-columns:1fr}}}}footer{{text-align:center;color:#676767}}</style><main><h1>ERP 模擬交易</h1><p>本機 PAD 演練，僅允許已核對的合成交易。</p><section><h2>交易查詢</h2><form method="get" action="/"><label>交易 ID<input id="erp-search-id" name="id" value="{esc(row[0],quote=True)}" required></label><button id="erp-search" type="submit">查詢交易</button></form><p id="erp-status" role="status">{esc(status or '等待操作')}</p></section><section><h2>交易輸入</h2><form method="post" action="/submit"><div class="grid">{fields}</div><p><button id="erp-submit" type="submit">提交模擬交易</button></p></form></section><section><h2>帳本（<span id="erp-count">{len(practice.rows())}</span> 筆）</h2><div class="scroll"><table><thead><tr>{headers}</tr></thead><tbody>{table}</tbody></table></div></section><footer>AlaAkita ERP 模擬交易 · v1.2.0</footer></main></html>'''
def handler(practice):
    class Handler(BaseHTTPRequestHandler):
        def send(self,content,status=200,kind='text/html'):
            body=content.encode('utf-8');self.send_response(status);self.send_header('Content-Type',kind+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.send('HOLD',403)
            path=urlsplit(self.path)
            if path.path=='/ledger.json':
                return self.send(json.dumps(practice.rows()),kind='application/json')
            if path.path!='/':return self.send('Not found',404)
            i=parse_qs(path.query).get('id',[''])[0]
            found=practice.lookup(i) if i else None
            self.send(page(practice,'FOUND' if found else 'NOT_FOUND' if i else '',found))
        def do_POST(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.send('HOLD',403)
            if self.path!='/submit':return self.send('Not found',404)
            # Reject browser-mediated cross-origin POST; normal same-origin form accepted.
            origin=self.headers.get('Origin')
            if origin and origin!=f'http://127.0.0.1:{self.server.server_port}':return self.send('HOLD',403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=4096:return self.send('HOLD',400)
                form=parse_qs(self.rfile.read(n).decode('utf-8'),keep_blank_values=True)
                if set(form)!=set(HEADER) or any(len(form[k])!=1 for k in HEADER):return self.send(page(practice,'HOLD'),400)
                r=tuple(form[k][0] for k in HEADER)
                result=practice.submit(r);self.send(page(practice,result,r),200 if result!='HOLD' else 409)
            except (ValueError,UnicodeError,sqlite3.Error):self.send(page(practice,'HOLD'),400)
    return Handler
def main():
    p=argparse.ArgumentParser();p.add_argument('packet');p.add_argument('--db',required=True);p.add_argument('--port',type=int,default=8765);p.add_argument('--accepted-sha256',required=True)
    a=p.parse_args()
    try:
        packet=json.loads(Path(a.packet).read_text(encoding='utf-8-sig'))
        if a.accepted_sha256!=packet['sha256']:raise ValueError('人工確認雜湊不符')
        practice=Practice(a.db,packet)
        with HTTPServer(('127.0.0.1',a.port),handler(practice)) as server:
            print(f'http://127.0.0.1:{server.server_port} (mock ERP; Ctrl+C to stop)',flush=True)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
        return 0
    except (ValueError,OSError,sqlite3.Error,KeyError) as e:print('HOLD:',e);return 2
if __name__=='__main__':sys.exit(main())
