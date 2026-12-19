import argparse,hashlib,json,sys,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from functools import partial
from browser_verify import Handler,SIZES,candidates
def main():
    p=argparse.ArgumentParser();p.add_argument('page',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--browser',default='');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    r={'status':'HOLD','page_sha256':hashlib.sha256(a.page.read_bytes()).hexdigest(),'scope':'local responsive browser, not physical mobile device','viewports':[]};code=2;server=None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=None
            for name,path in candidates(pw.chromium.executable_path,a.browser):
                try:browser=pw.chromium.launch(executable_path=path,headless=True,timeout=10000);r['browser']=name;break
                except Exception:continue
            if browser is None:r['reason']='No launchable existing browser; no install attempted.'
            else:
                try:
                    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(a.page.resolve().parent)))
                    threading.Thread(target=server.serve_forever,daemon=True).start()
                    origin=f'http://127.0.0.1:{server.server_port}'
                    for w,h in SIZES:
                        ctx=browser.new_context(viewport={'width':w,'height':h},is_mobile=w<768,has_touch=w<768)
                        try:
                            page=ctx.new_page();errors=[];external=[]
                            page.on('pageerror',lambda e:errors.append(str(e)))
                            def route(req):
                                if req.request.url.startswith(origin+'/'):req.continue_()
                                else:external.append(True);req.abort()
                            page.route('**/*',route)
                            p=page.goto(origin+'/'+a.page.name);assert p and p.status==200
                            assert page.locator('h1').inner_text()=='流程自動化與故障復原'
                            for e in page.locator('summary').all():e.click()
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                            for e in page.locator('.table-wrap').all():
                                assert e.evaluate('e=>{let m=e.scrollWidth-e.clientWidth;if(m<=1)return true;e.scrollLeft=m;return e.scrollLeft>0}')
                            assert not errors and not external
                            page.screenshot(path=str(a.out/f'{w}x{h}.png'),full_page=True)
                            r['viewports'].append({'width':w,'height':h,'status':'PASS'})
                        finally:ctx.close()
                    r['status']='PASS';code=0
                finally:browser.close()
    except ImportError:r['reason']='Playwright unavailable'
    except KeyboardInterrupt:r['reason']='interrupted'
    except Exception as e:r['status']='FAILED';r['reason']=type(e).__name__;code=1
    finally:
        if server:server.shutdown();server.server_close()
        r['exit_code']=code;(a.out/'browser.json').write_text(json.dumps(r,indent=2)+'\n')
        print(f'{r["status"]} | exit {code}')
    return code
if __name__=='__main__':sys.exit(main())
