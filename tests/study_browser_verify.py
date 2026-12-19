"""Optional actual browser check of the new study page, using existing browser discovery."""
import argparse, hashlib, json, sys, threading
from datetime import datetime, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from browser_verify import ROOT, SIZES, Handler, candidates
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--browser',default='');a=parser.parse_args()
    out=ROOT/'reports'/('study-browser-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True)
    report={'status':'HOLD','scope':'local study page; simulated viewports, not physical devices',
            'page_sha256':hashlib.sha256((ROOT/'public/case-study/index.html').read_bytes()).hexdigest(),'viewports':[]}
    code=2;server=None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=None
            for name,path in candidates(pw.chromium.executable_path,a.browser):
                try:
                    browser=pw.chromium.launch(executable_path=path,headless=True,timeout=10000)
                    report['browser']=name;break
                except Exception:continue
            if browser is None:report['reason']='No launchable existing browser; no download attempted.'
            else:
                try:
                    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'public')))
                    threading.Thread(target=server.serve_forever,daemon=True).start()
                    origin=f'http://127.0.0.1:{server.server_port}'
                    for w,h in SIZES:
                        ctx=browser.new_context(viewport={'width':w,'height':h},is_mobile=w<768,has_touch=w<768)
                        try:
                            page=ctx.new_page();page.set_default_timeout(10000)
                            errors=[];external=[]
                            page.on('pageerror',lambda e:errors.append(type(e).__name__))
                            page.on('request',lambda r:external.append('external') if not r.url.startswith(origin+'/') else None)
                            def route(r):
                                if r.request.url.startswith(origin+'/'):r.continue_()
                                else:r.abort()
                            page.route('**/*',route)
                            response=page.goto(origin+'/case-study/index.html');assert response and response.status==200
                            assert page.locator('h1').inner_text()=='WMS–ERP 流程改善研究'
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                            assert page.locator('table tbody tr').count()==6
                            for wrap in page.locator('.table-wrap').all():
                                assert wrap.evaluate('e=>e.scrollWidth<=e.clientWidth+1 || getComputedStyle(e).overflowX==="auto"')
                                assert wrap.evaluate('e=>{const need=e.scrollWidth-e.clientWidth;if(need<=1)return true;e.scrollLeft=need;return e.scrollLeft>0}')
                                wrap.evaluate('e=>e.scrollLeft=0')
                            page.screenshot(path=str(out/f'{w}x{h}.png'),full_page=True)
                            page.get_by_role('link',name='原始實驗與驗收證據').click()
                            page.wait_for_url(origin+'/index.html')
                            assert not errors and not external
                            report['viewports'].append({'width':w,'height':h,'status':'PASS'})
                        finally:ctx.close()
                    report['status']='PASS';code=0
                finally:browser.close()
    except ImportError:report['reason']='Playwright not installed'
    except KeyboardInterrupt:report['reason']='Interrupted'
    except Exception as e:report['status']='FAILED';report['reason']=type(e).__name__;code=1
    finally:
        if server:server.shutdown();server.server_close()
        report['exit_code']=code
        (out/'study-browser-report.json').write_text(json.dumps(report,indent=2)+'\n')
        print(f'{report["status"]} | exit {code} | {out.relative_to(ROOT)}/study-browser-report.json')
    return code
if __name__=='__main__':sys.exit(main())
