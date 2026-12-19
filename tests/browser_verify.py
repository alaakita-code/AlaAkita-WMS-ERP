"""Offline browser regression: no install, no external site, no real ERP."""
from __future__ import annotations
import argparse, csv, hashlib, importlib.metadata, io, json, os, platform, shutil, sys, threading, time
from collections import Counter
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(1280, 900), (390, 844), (320, 720)]
COUNTS = {"all": 16, "HTTP": 10, "FAULT_INJECTION": 5, "PRECHECK": 1}
LABELS = {"HTTP": "HTTP", "FAULT_INJECTION": "故障注入", "PRECHECK": "前置檢查"}

def candidates(managed: str = "", explicit: str = ""):
    """Only existing files; actual usability is determined by a launch."""
    raw = [("指定瀏覽器", explicit), ("Playwright Chromium", managed)]
    raw += [(name, shutil.which(exe) or "") for name, exe in [
        ("Chrome","google-chrome"),("Chrome","chrome"),("Chromium","chromium"),
        ("Chromium","chromium-browser"),("Edge","microsoft-edge"),("Edge","msedge")]]
    for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(key)
        if base:
            raw.extend([("Chrome",str(Path(base)/"Google/Chrome/Application/chrome.exe")),
                        ("Edge",str(Path(base)/"Microsoft/Edge/Application/msedge.exe"))])
    raw += [("Chrome","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            ("Edge","/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    seen = set()
    for name, file in raw:
        if file and Path(file).is_file():
            p = str(Path(file).resolve())
            if p not in seen:
                seen.add(p); yield name,p

def compare_csv(raw: bytes, expected: list[list[str]]):
    if not raw.startswith(b"\xef\xbb\xbf"):
        raise AssertionError("CSV 缺少 UTF-8 BOM")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    if rows != expected:
        raise AssertionError("CSV 欄位、資料、次序或筆數與公開驗收基準不同")

class ClipboardMismatch(AssertionError):
    def __init__(self, expected, actual):
        def summary(value):
            return {"length": len(value), "crlf": value.count("\r\n"),
                    "lf_only": value.count("\n")-value.count("\r\n"),
                    "cr_only": value.count("\r")-value.count("\r\n")}
        self.details = {"expected": summary(expected), "actual": summary(actual),
                        "comparison": "exact after CRLF-to-LF canonicalization"}
        super().__init__("剪貼簿文字不一致（僅允許 CRLF/LF 差異）")

def compare_clipboard(expected: str, actual: str):
    # Windows clipboard may convert LF to CRLF. Never strip spaces,
    # truncate, ignore added lines or accept a success toast by itself.
    if expected.replace("\r\n","\n") != actual.replace("\r\n","\n"):
        raise ClipboardMismatch(expected,actual)
    return {"raw_equal": expected == actual,
            "newline_normalized": expected != actual,
            "expected_length":len(expected), "actual_length":len(actual)}

def evidence_rows():
    with (ROOT/"evidence/windows-scenarios.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.reader(f))
    assert rows[0]==["case_id","method","result","detail"]
    assert len(rows)==17 and len({r[0] for r in rows[1:]})==16
    assert Counter(r[1] for r in rows[1:])=={k:v for k,v in COUNTS.items() if k!="all"}
    return rows

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def check_view(browser, origin, expected, out, width, height):
    context=browser.new_context(viewport={"width":width,"height":height},
        is_mobile=width<768, has_touch=width<768, device_scale_factor=1,
        accept_downloads=True, reduced_motion="reduce")
    page=context.new_page()
    page.set_default_timeout(7000)
    errors=[]; external=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(r):
        if r.request.url.startswith(origin+"/"): r.continue_()
        else: external.append(r.request.url.split(":")[0]);r.abort()
    context.route("**/*",route)
    name=f"{width}x{height}";checks=[]
    def check(label,fn):
        try:
            details=fn()
            result={"name":label,"status":"PASS"}
            if isinstance(details,dict):result["details"]=details
            checks.append(result)
        except Exception as e:
            result={"name":label,"status":"FAILED","reason":type(e).__name__}
            if isinstance(e,ClipboardMismatch):result["details"]=e.details
            checks.append(result)
    try:
        response=page.goto(origin+"/",wait_until="load",timeout=15000)
        assert response and response.ok
        page.locator("#cases tr").first.wait_for()
        def bounds():
            dims=page.evaluate("() => ({w:innerWidth,scroll:document.documentElement.scrollWidth})")
            assert dims["w"]<=width+1 and dims["scroll"]<=dims["w"]+1, dims
            assert page.locator("h1").is_visible()
            assert page.locator(".mobile-nav").is_visible()==(width<768)
        check("RWD 頁面無水平溢出及導覽切換",bounds)
        page.screenshot(path=str(out/f"{name}-overview.png"),full_page=False)
        def navigation():
            for target in ("architecture","evidence","reproduce","overview"):
                link=page.locator(f'nav a[href="#{target}"]:visible')
                assert link.count()==1
                link.click()
                page.wait_for_function("(id)=>location.hash==='#'+id",arg=target)
                assert page.locator(f"#{target}").is_visible()
        check("四個導覽錨點",navigation)
        def filters():
            for fl,n in COUNTS.items():
                page.locator(f'button[data-filter="{fl}"]').click()
                want=[r for r in expected[1:] if fl=="all" or r[1]==fl]
                got=page.locator("#cases tr").evaluate_all(
                    "(rows)=>rows.map(r=>Array.from(r.cells,c=>c.textContent))")
                assert got==[[r[0],LABELS[r[1]],r[2],r[3]] for r in want]
                assert len(got)==n
                assert page.locator(f'button[data-filter="{fl}"]').get_attribute("aria-pressed")=="true"
                assert page.locator('button[data-filter][aria-pressed="true"]').count()==1
        check("四組篩選及全部欄位內容",filters)
        def table_scroll():
            box=page.locator(".table-scroll")
            dims=box.evaluate("(el)=>({client:el.clientWidth,scroll:el.scrollWidth})")
            if width<768:
                assert dims["scroll"]>dims["client"]
                box.evaluate("(el)=>el.scrollLeft=el.scrollWidth")
                assert box.evaluate("(el)=>el.scrollLeft")>0
                box.evaluate("(el)=>el.scrollLeft=0")
        check("手機寬表可水平捲動",table_scroll)
        def download():
            page.locator('button[data-filter="PRECHECK"]').click()
            with page.expect_download(timeout=10000) as d:
                page.locator("#download").click()
            assert d.value.suggested_filename=="windows-scenarios.csv"
            compare_csv(Path(d.value.path()).read_bytes(),expected)
            page.locator('button[data-filter="all"]').click()
        check("篩選後下載仍完整、逐欄比對及 BOM",download)
        def clipboard():
            context.grant_permissions(["clipboard-read","clipboard-write"],origin=origin)
            page.locator("#copy").click()
            page.wait_for_function("()=>document.querySelector('#toast').textContent==='指令已複製'")
            actual=page.evaluate("()=>navigator.clipboard.readText()")
            expected=page.locator("#cmd").text_content()
            return compare_clipboard(expected,actual)
        check("實際剪貼簿內容",clipboard)
        def fallback():
            # Simulate a denied clipboard API, in a real browser; not proof of OS permission behaviour.
            page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:()=>Promise.reject(new Error('test denial'))}})}")
            page.locator("#copy").click()
            page.wait_for_function("()=>document.querySelector('#toast').textContent==='已選取指令，請複製'")
            assert page.evaluate("()=>getSelection().toString()")==page.locator("#cmd").text_content()
        check("剪貼簿拒絕注入後選取文字",fallback)
        # Capture the evidence page after transient copy feedback disappears.
        page.locator("#toast").wait_for(state="hidden",timeout=5000)
        page.locator('nav a[href="#evidence"]:visible').click()
        page.screenshot(path=str(out/f"{name}-evidence.png"),full_page=False)
        check("無 JavaScript 執行錯誤及外部請求",lambda: assert_clean(errors,external))
    except Exception as e:
        checks.append({"name":"頁面啟動或截圖","status":"FAILED","reason":type(e).__name__})
        try:page.screenshot(path=str(out/f"{name}-failure.png"))
        except Exception:pass
    finally:context.close()
    return {"viewport":name,"status":"PASS" if checks and all(c["status"]=="PASS" for c in checks) else "FAILED","checks":checks}

def assert_clean(errors,external):
    assert not errors and not external

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--browser",default="",help="選用現有 Chrome/Edge/Chromium 執行檔")
    p.add_argument("--preflight",action="store_true",help="只確認實際啟動，不執行 UI")
    a=p.parse_args()
    stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    out=ROOT/"reports"/("browser-"+stamp);out.mkdir(parents=True)
    report={"status":"HOLD","scope":"公開作品集，本機 Chromium 系瀏覽器的模擬視窗尺寸，非實體手機",
        "page_sha256":hashlib.sha256((ROOT/"public/index.html").read_bytes()).hexdigest(),
        "os":platform.system(),"python":platform.python_version(),"attempts":[],"viewports":[]}
    code=2;server=None
    try:
        from playwright.sync_api import sync_playwright
        report["playwright"]=importlib.metadata.version("playwright")
        expected=evidence_rows()
        with sync_playwright() as pw:
            browser=None
            for name,path in candidates(pw.chromium.executable_path,a.browser):
                try:
                    browser=pw.chromium.launch(executable_path=path,headless=True,timeout=10000)
                    report["attempts"].append({"candidate":name,"status":"READY"})
                    report["browser"]=name;report["browser_version"]=browser.version;break
                except Exception as e:
                    report["attempts"].append({"candidate":name,"status":"HOLD","reason":type(e).__name__})
            if browser is None:
                report["reason"]="沒有可啟動的 Chrome、Chromium 或 Edge；未下載任何軟體。"
            else:
                try:
                    if a.preflight: report["status"]="READY";code=0
                    else:
                        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(ROOT/"public")))
                        threading.Thread(target=server.serve_forever,daemon=True).start()
                        origin=f"http://127.0.0.1:{server.server_port}"
                        for width,height in SIZES:
                            report["viewports"].append(check_view(browser,origin,expected,out,width,height))
                        report["status"]="PASS" if all(r["status"]=="PASS" for r in report["viewports"]) else "FAILED"
                        code=0 if report["status"]=="PASS" else 1
                finally:browser.close()
    except ImportError:
        report["reason"]="缺少 Python Playwright；請使用已安裝該套件的 Python 環境。"
    except KeyboardInterrupt:
        report["status"]="HOLD";report["reason"]="人工停止";code=2
    except Exception as e:
        report["status"]="FAILED";report["reason"]=type(e).__name__;code=1
    finally:
        if server:server.shutdown();server.server_close()
        report["exit_code"]=code
        (out/"browser-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(f"{report['status']} | exit {code} | reports/{out.name}/browser-report.json")
        if report.get("reason"):print(report["reason"])
    return code

if __name__=="__main__":sys.exit(main())
