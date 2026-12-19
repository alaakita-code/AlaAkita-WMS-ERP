"""Isolated, loopback-only mock ERP test runner. No production or PAD access."""
import csv
import datetime as dt
import hashlib
import html
import json
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from html.parser import HTMLParser
from http.server import HTTPServer
from pathlib import Path
from pipeline import HEADER, validate, read_csv
from excel_bridge import stage, packet
from pad_target import Practice, handler

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "tests/fixtures/accepted-history.csv"
FIXTURE_SHA = "e3227e481698185ea2a67943abdbedc42f9b528df098b306f3764daa10c5a114"
EXPECTED_QUEUE = [
    ("TX-003","2026-12-01","TPE-001","ANT-01","IN","4"),
    ("TX-004","2026-12-02","TPE-002","SFP-10G","OUT","3"),
    ("TX-005","2026-12-03","TPE-003","FIBER-10M","IN","12"),
]
AUDIT_FIELDS = ("timestamp","batch_id","case_id","transaction_id","query_status","action","result","post_status")
class OracleFailure(RuntimeError): pass

def require(condition, message):
    if not condition:
        raise OracleFailure(message)

def compare_transaction(expected, actual):
    if len(expected)!=len(HEADER) or actual is None or len(actual)!=len(HEADER):
        raise ValueError("Invalid transaction shape")
    return next(("CONFLICT_"+k for k,x,y in zip(HEADER,expected,actual) if x!=y),None)

def entry(row, status, action, result, post_status=""):
    return dict(transaction_id=row[0] if row else "",query_status=status,action=action,result=result,post_status=post_status)

def execute_batch(client, rows):
    """Preflight whole batch; stop on first invalid/conflict; no blind retries."""
    evidence=[]; pending=[]; seen=set()
    for row in rows:
        if not validate(row) or row[0] in seen:
            return evidence+[entry(row,"NOT_QUERIED","HOLD","INVALID_OR_DUPLICATE")]
        seen.add(row[0])
        try:
            status,actual=client.query(row)
            if status=="FOUND":
                conflict=compare_transaction(row,actual)
                if conflict: return evidence+[entry(row,status,"HOLD",conflict)]
                evidence.append(entry(row,status,"SKIP","SUCCESS"))
            elif status=="NOT_FOUND" and actual is None:
                pending.append(row)
            else:
                return evidence+[entry(row,status,"HOLD","FAILED")]
        except (ValueError,OSError,urllib.error.URLError):
            return evidence+[entry(row,"UNKNOWN","HOLD","QUERY_ERROR")]
    for row in pending:
        # Requery immediately before each submission to avoid known stale data.
        try:
            status,actual=client.query(row)
            if status=="FOUND":
                conflict=compare_transaction(row,actual)
                if conflict: return evidence+[entry(row,status,"HOLD",conflict)]
                evidence.append(entry(row,status,"SKIP","SUCCESS"));continue
            if status!="NOT_FOUND" or actual is not None:
                return evidence+[entry(row,status,"HOLD","FAILED")]
        except (ValueError,OSError,urllib.error.URLError):
            return evidence+[entry(row,"UNKNOWN","HOLD","QUERY_ERROR")]
        try:
            result=client.post(row)
        except (ValueError,OSError,urllib.error.URLError):
            return evidence+[entry(row,"NOT_FOUND","HOLD","SUBMISSION_UNCERTAIN")]
        if result!="POSTED":
            return evidence+[entry(row,"NOT_FOUND","HOLD","POST_STATUS_UNKNOWN" if result not in ("HOLD","ALREADY_PRESENT") else "POST_REJECTED",result)]
        try:
            status,actual=client.query(row)
            if status!="FOUND" or compare_transaction(row,actual):
                return evidence+[entry(row,"NOT_FOUND","HOLD","POST_VERIFY_FAILED",result)]
        except (ValueError,OSError,urllib.error.URLError):
            return evidence+[entry(row,"NOT_FOUND","HOLD","POST_VERIFY_FAILED",result)]
        evidence.append(entry(row,"NOT_FOUND","POST","SUCCESS",result))
    return evidence

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.in_status=False;self.status_parts=[];self.fields={};self.status_count=0
        self.feed(source)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id")=="erp-status":
            self.in_status=True;self.status_count+=1
        if tag=="input" and a.get("id") in {"erp-"+k for k in HEADER}:
            k=a["id"][4:]
            if k in self.fields: raise ValueError("Duplicate ERP field")
            self.fields[k]=a.get("value","")
    def handle_endtag(self,tag):
        if tag=="p" and self.in_status:self.in_status=False
    def handle_data(self,data):
        if self.in_status:self.status_parts.append(data)
    @property
    def status(self):
        if self.status_count!=1:raise ValueError("Missing or duplicate ERP status")
        return "".join(self.status_parts).strip()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class LocalERP:
    """No configurable host, no proxy, no redirect, isolated ephemeral port."""
    def __init__(self, port):
        self.base=f"http://127.0.0.1:{int(port)}"
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(self,path,data=None):
        try:
            with self.opener.open(self.base+path,data=data,timeout=3) as response:
                return response.status,response.read(1_000_001).decode("utf-8")
        except urllib.error.HTTPError as e:
            with e:
                if e.code!=409:raise
                return e.code,e.read(1_000_001).decode("utf-8")
    def query(self,row):
        code,source=self.request("/?"+urllib.parse.urlencode({"id":row[0]}))
        if code!=200:raise ValueError("Unexpected query response")
        p=Page(source);status=p.status
        if status=="FOUND":
            return status,tuple(p.fields[k] for k in HEADER) if set(p.fields)==set(HEADER) else ()
        return status,None
    def post(self,row):
        code,source=self.request("/submit",urllib.parse.urlencode(dict(zip(HEADER,row))).encode("ascii"))
        status=Page(source).status
        if (code,status) not in ((200,"POSTED"),(200,"ALREADY_PRESENT"),(409,"HOLD")):
            return "INVALID_RESPONSE"
        return status
    def ledger(self):
        code,source=self.request("/ledger.json")
        if code!=200:raise ValueError("Unexpected ledger response")
        return [tuple(row) for row in json.loads(source)]

@contextmanager
def isolated_erp(db):
    current,history=ROOT/"data/current.csv",ROOT/"data/history.csv"
    spec=stage(current,history)
    require(spec["expected_queue"]==[list(r) for r in EXPECTED_QUEUE],"Queue differs from independent fixed baseline")
    pack=packet(current,history,{"status":spec["expected_status"],"counts":spec["expected_counts"],"queue":spec["expected_queue"]},"PYTHON_SIMULATION_NOT_VBA")
    practice=Practice(db,pack)
    with HTTPServer(("127.0.0.1",0),handler(practice)) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:yield LocalERP(server.server_port)
        finally:server.shutdown();thread.join()

class Inject:
    """Fault injection only in isolated tests; never touches underlying ledger."""
    def __init__(self,client,mode):self.client=client;self.mode=mode;self.post_calls=0
    def query(self,row):
        status,actual=self.client.query(row)
        if self.mode=="unknown":return "TEST_UNKNOWN",None
        if self.mode=="transaction_id" and status=="FOUND":return status,("TEST_TX_MISMATCH",)+actual[1:]
        if self.mode=="verify_mismatch" and status=="FOUND":return status,actual[:-1]+("999",)
        return status,actual
    def post(self,row):
        self.post_calls+=1
        if self.mode=="post_unknown":return "TEST_UNKNOWN"
        if self.mode=="lost_ack":
            self.client.post(row)
            raise OSError("Injected lost acknowledgement")
        return self.client.post(row)

def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")

def render_report(out,report):
    def esc(s):return html.escape(str(s))
    rows="".join("<tr><td>"+esc(c["id"])+"</td><td>"+esc(c["method"])+"</td><td>"+esc(c["status"])+"</td><td>"+esc(c.get("detail",""))+"</td></tr>" for c in report["cases"])
    (out/"report.html").write_text("""<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AlaAkita WMS–ERP 驗證報告</title><style>body{font:16px system-ui,sans-serif;background:#f5f5f3;color:#272727;margin:0}main{max-width:920px;margin:auto;padding:24px 16px}section{background:white;padding:20px;border:1px solid #ddd;border-radius:12px}h1{font-size:clamp(25px,5vw,36px)}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #ddd;text-align:left}a{color:#2058a0}footer{padding:18px 0;color:#666;text-align:center}</style><main><h1>AlaAkita WMS–ERP 驗證報告</h1><section>"""+f"<h2>{esc(report['status'])} · {report['passed']} / {len(report['cases'])}</h2><p>隔離的 Python HTTP 模擬測試；不等同 Windows PAD 實機驗收。<p><a href='audit.csv'>稽核 CSV</a> · <a href='result.json'>JSON 結果</a></p><div class='scroll'><table><thead><tr><th>案例</th><th>方法</th><th>結果</th><th>說明</th></tr></thead><tbody>{rows}</tbody></table></div></section><footer>AlaAkita WMS–ERP · v1.3.0</footer></main></html>",encoding="utf-8")

def run_suite(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    require(hashlib.sha256(FIXTURE.read_bytes()).hexdigest()==FIXTURE_SHA,"Accepted fixture hash mismatch")
    expected=read_csv(FIXTURE); initial=expected[:2]
    cases=[];batch_id=out.name
    with (out/"audit.csv").open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=AUDIT_FIELDS);writer.writeheader()
        def case(id,method,client,rows,results,baseline,after,action=None):
            before=client.client.ledger() if isinstance(client,Inject) else client.ledger()
            require(before==baseline,id+" start ledger differs")
            actual=execute_batch(client,rows)
            for a in actual:writer.writerow(dict(a,timestamp=dt.datetime.now().astimezone().isoformat(),batch_id=batch_id,case_id=id))
            f.flush()
            end=client.client.ledger() if isinstance(client,Inject) else client.ledger()
            got=[a["result"] for a in actual]
            ok=got==results and end==after and (action is None or [a["action"] for a in actual]==action)
            cases.append(dict(id=id,method=method,status="PASS" if ok else "FAIL",expected=results,actual=got,before_count=len(before),after_count=len(end),detail="; ".join(got)))
            require(ok,id+" failed; see report")
        try:
            with isolated_erp(out/"mock.db") as c:
                case("POST_NEW","HTTP",c,EXPECTED_QUEUE,["SUCCESS"]*3,initial,expected,["POST"]*3)
                case("REPLAY","HTTP",c,EXPECTED_QUEUE,["SUCCESS"]*3,expected,expected,["SKIP"]*3)
                for idx,val in enumerate(("","2026-12-09","TPE-002","ANT-02","OUT","40")):
                    if idx==0:continue
                    row=list(EXPECTED_QUEUE[0]);row[idx]=val
                    case("CONFLICT_"+HEADER[idx],"HTTP",c,[tuple(row)],["CONFLICT_"+HEADER[idx]],expected,expected,["HOLD"])
                case("CONFLICT_transaction_id","FAULT_INJECTION",Inject(c,"transaction_id"),[EXPECTED_QUEUE[0]],["CONFLICT_transaction_id"],expected,expected,["HOLD"])
                case("UNKNOWN_QUERY","FAULT_INJECTION",Inject(c,"unknown"),[EXPECTED_QUEUE[0]],["FAILED"],expected,expected,["HOLD"])
                case("INVALID_INPUT","PRECHECK",c,[EXPECTED_QUEUE[0][:-1]+("0",)],["INVALID_OR_DUPLICATE"],expected,expected,["HOLD"])
                dump(out/"ledger.json",c.ledger())
            with isolated_erp(out/"batch-hold.db") as c:
                conflict=initial[0][:-1]+("99",)
                case("BATCH_HOLD","HTTP",c,[EXPECTED_QUEUE[0],conflict],["CONFLICT_quantity"],initial,initial,["HOLD"])
                case("REJECT_POST","HTTP",c,[("TX-999","2026-12-01","TPE-001","ANT-01","IN","4")],["POST_REJECTED"],initial,initial,["HOLD"])
                case("UNKNOWN_POST","FAULT_INJECTION",Inject(c,"post_unknown"),[EXPECTED_QUEUE[0]],["POST_STATUS_UNKNOWN"],initial,initial,["HOLD"])
                case("POST_VERIFY_MISMATCH","FAULT_INJECTION",Inject(c,"verify_mismatch"),[EXPECTED_QUEUE[0]],["POST_VERIFY_FAILED"],initial,initial+[EXPECTED_QUEUE[0]],["HOLD"])
            with isolated_erp(out/"lost-ack.db") as c:
                fault=Inject(c,"lost_ack")
                case("LOST_ACK","FAULT_INJECTION",fault,[EXPECTED_QUEUE[0]],["SUBMISSION_UNCERTAIN"],initial,initial+[EXPECTED_QUEUE[0]],["HOLD"])
                require(fault.post_calls==1,"Unexpected retry")
                case("REQUERY_AFTER_LOST_ACK","HTTP",c,[EXPECTED_QUEUE[0]],["SUCCESS"],initial+[EXPECTED_QUEUE[0]],initial+[EXPECTED_QUEUE[0]],["SKIP"])
        except Exception as err:
            cases.append(dict(id="RUN_ABORTED",method="RUNNER",status="FAIL",detail=str(err)))
    passed=sum(c["status"]=="PASS" for c in cases)
    report=dict(version="1.3.0",status="VERIFIED" if passed==len(cases) and passed==16 else "FAILED",passed=passed,cases=cases,fixture_sha256=FIXTURE_SHA,scope="isolated mock only",pad="NOT RUN",real_erp="HOLD")
    dump(out/"result.json",report);render_report(out,report)
    return report
