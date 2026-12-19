"""Real browser only: check release page and links, no external ERP."""
import hashlib,json,sys,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from functools import partial
from browser_verify import Handler,SIZES,candidates
ROOT=Path(__file__).resolve().parents[1]
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    report={'status':'HOLD','viewports':[],'scope':'release page only; responsive viewport emulation','page_sha256':hashlib.sha256((ROOT/'public/release/index.html').read_bytes()).hexdigest()}
    code=2;server=None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=None
            for name,path in candidates(pw.chromium.executable_path):
                try:browser=pw.chromium.launch(executable_path=path,headless=True,timeout=10000);break
                except Exception:continue
            if browser is None:report['reason']='NO_LAUNCHABLE_BROWSER';return code
            try:
                server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'public/release')))
                threading.Thread(target=server.serve_forever,daemon=True).start()
                origin=f'http://127.0.0.1:{server.server_port}'
                for w,h in SIZES:
                    ctx=browser.new_context(viewport={'width':w,'height':h},is_mobile=w<768,has_touch=w<768,accept_downloads=True)
                    try:
                        page=ctx.new_page();errors=[];external=[]
                        page.on('pageerror',lambda e:errors.append(type(e).__name__))
                        def route(req):
                            if req.request.url.startswith(origin+'/'):req.continue_()
                            else:external.append(True);req.abort()
                        page.route('**/*',route)
                        response=page.goto(origin+'/');assert response and response.status==200
                        assert page.locator('h1').inner_text()=='WMS–ERP 交易自動化實驗'
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                        nav=page.locator('nav.mobile' if w<=800 else 'nav .links')
                        for anchor in ('overview','workflow','evidence','details'):
                            nav.locator(f'a[href="#{anchor}"]').click();assert page.evaluate('location.hash')=='#'+anchor
                        page.locator('summary').first.click();assert page.locator('tbody tr').count()==20
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                        assert page.locator('.table-wrap').evaluate('e=>{if(e.scrollWidth<=e.clientWidth)return true;e.scrollLeft=e.scrollWidth;return e.scrollLeft>0}')
                        with page.expect_download() as d:page.get_by_text('下載匿名驗收摘要 JSON').click()
                        assert d.value.path().read_bytes()==(ROOT/'public/release/verification.json').read_bytes()
                        page.locator('summary').nth(1).click()
                        assert page.locator('details').nth(1).get_attribute('open') is not None
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                        with page.expect_download() as d:page.get_by_text('下載專案驗收與量測資料 JSON').click()
                        assert d.value.path().read_bytes()==(ROOT/'public/release/project-evidence.json').read_bytes()
                        for link in page.locator('.more a').all():
                            href=link.get_attribute('href');rsp=ctx.request.get(origin+'/'+href);assert rsp.ok
                        assert page.locator('a[href="https://github.com/alaakita-code/AlaAkita-WMS-ERP"]').count()==1
                        assert page.locator('#impact').get_by_text('99.20%').is_visible()
                        page.screenshot(path=str(out/f'{w}x{h}.png'),full_page=True)
                        assert not errors and not external
                        report['viewports'].append({'width':w,'height':h,'status':'PASS'})
                    finally:ctx.close()
                report['status']='PASS';code=0
            finally:browser.close()
    except ImportError:report['reason']='PLAYWRIGHT_UNAVAILABLE'
    except Exception as e:report['status']='FAILED';report['reason']=type(e).__name__+': '+str(e)[:200];code=1
    finally:
        if server:server.shutdown();server.server_close()
        report['exit_code']=code;(out/'browser.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(f'{report["status"]} | exit {code}')
    return code
if __name__=='__main__':sys.exit(main(Path(sys.argv[1])))
