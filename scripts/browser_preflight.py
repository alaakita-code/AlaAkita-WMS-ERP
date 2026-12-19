"""Browser environment gate. One bounded repair per missing component, no admin."""
from __future__ import annotations
import argparse, datetime, importlib.util, json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from browser_verify import candidates
PIN = 'playwright==1.62.0'
MIN_INSTALL_FREE = 1024**3

def classify(message):
    m = message.lower()
    if ('403' in m and ('forbidden' in m or 'not allowed' in m)) or 'calls to this url are not allowed' in m:
        return 'DOWNLOAD_DENIED'
    if 'permission denied' in m or 'access is denied' in m:
        return 'PERMISSION_DENIED'
    if 'shared libraries' in m or 'missing dependencies' in m or 'host system is missing' in m:
        return 'MISSING_OS_DEPENDENCIES'
    if 'not found' in m or 'executable doesn\'t exist' in m or 'no such file' in m:
        return 'MISSING_EXECUTABLE'
    return 'LAUNCH_OR_INSTALL_FAILED'

def probe():
    result={'status':'HOLD','attempts':[]}
    if importlib.util.find_spec('playwright') is None:
        result['reason']='PLAYWRIGHT_MISSING';return result
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            for name,path in candidates(pw.chromium.executable_path):
                browser=None
                try:
                    browser=pw.chromium.launch(executable_path=path,headless=True,timeout=10000)
                    page=browser.new_page()
                    page.set_content('<h1>Browser smoke test</h1>',timeout=5000)
                    assert page.locator('h1').inner_text(timeout=5000)=='Browser smoke test'
                    assert page.evaluate('2+2')==4
                    result.update(status='READY',browser=name,browser_version=browser.version)
                    result['attempts'].append({'candidate':name,'status':'READY'})
                    return result
                except Exception as e:
                    result['attempts'].append({'candidate':name,'status':'HOLD','reason':classify(str(e))})
                finally:
                    if browser:browser.close()
    except Exception as e:
        result['reason']=classify(str(e));return result
    result['reason']='NO_LAUNCHABLE_BROWSER'
    return result

def command(args,timeout,log):
    env=dict(os.environ,PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT='10000',PIP_DISABLE_PIP_VERSION_CHECK='1')
    try:
        run=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout,env=env)
        raw=run.stdout or b''
        log.write_bytes(raw)
        return {'exit_code':run.returncode,'reason':'OK' if run.returncode==0 else classify(raw.decode('utf-8','replace'))}
    except subprocess.TimeoutExpired as e:
        log.write_bytes(e.stdout or b'')
        return {'exit_code':2,'reason':'TIMEOUT'}
    except OSError as e:
        log.write_text(type(e).__name__,encoding='utf-8')
        return {'exit_code':2,'reason':classify(str(e))}

def check_runtime(python,out,tag):
    path=out/(tag+'.json')
    run=command([str(python),'-B',str(ROOT/'scripts/browser_preflight.py'),'--probe'],75,path)
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
        if run['exit_code']==0 and data['status'] in ('READY','HOLD'):
            return data
    except (OSError,ValueError,KeyError):pass
    return {'status':'HOLD','reason':'PROBE_FAILED','attempts':[]}

def free_on(path):
    while not path.exists() and path!=path.parent:path=path.parent
    return shutil.disk_usage(path).free

def venv_python(root):
    return root/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

def browser_cache():
    custom=os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
    if custom and custom!='0':return Path(custom).expanduser()
    if custom=='0':return ROOT
    if os.name=='nt':return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ms-playwright'
    if sys.platform=='darwin':return Path.home()/'Library/Caches/ms-playwright'
    return Path(os.environ.get('XDG_CACHE_HOME',str(Path.home()/'.cache')))/'ms-playwright'

def gate(out,repair=True,retry=False,root=ROOT):
    out.mkdir(parents=True,exist_ok=False)
    report={'status':'HOLD','repair_enabled':repair,'checks':[],'repair_steps':[]}
    python=Path(sys.executable)
    venv=root/'.venv-browser'; cached=venv_python(venv)
    marker=root/'.browser-state/download-denied.json'
    def finish(reason, status='HOLD'):
        report.update(status=status,reason=reason)
        (out/'environment.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        return report,python
    if sys.version_info<(3,10):return finish('PYTHON_VERSION')
    result=check_runtime(python,out,'initial-probe');report['checks'].append(result)
    if result['status']=='READY':
        marker.unlink(missing_ok=True);return finish('EXISTING_BROWSER','READY')
    if cached.is_file() and cached!=python:
        candidate=check_runtime(cached,out,'cached-probe');report['checks'].append(candidate)
        if candidate['status']=='READY':
            python=cached;marker.unlink(missing_ok=True);return finish('CACHED_BROWSER','READY')
        # Reuse cached virtual environment only when it actually has Playwright.
        if candidate['reason'] not in ('PLAYWRIGHT_MISSING','PROBE_FAILED'):
            python=cached;result=candidate
    if not repair:return finish('OFFLINE_OR_REPAIR_DISABLED')
    if marker.is_file() and not retry:return finish('PREVIOUS_DOWNLOAD_DENIED')
    if min(free_on(root),free_on(browser_cache()))<MIN_INSTALL_FREE:return finish('INSTALL_DISK_LOW')
    def step(name,args,timeout):
        status=command(args,timeout,out/(name+'.log'))
        report['repair_steps'].append(dict(name=name,**status))
        if status['reason']=='DOWNLOAD_DENIED':
            marker.parent.mkdir(parents=True,exist_ok=True)
            marker.write_text(json.dumps({'reason':'DOWNLOAD_DENIED','at':datetime.datetime.now(datetime.timezone.utc).isoformat()}),encoding='utf-8')
        return status
    if result['reason']=='PLAYWRIGHT_MISSING':
        if not cached.is_file():
            r=step('create-venv',[str(python),'-m','venv',str(venv)],120)
            if r['exit_code']!=0:return finish(r['reason'])
        python=cached
        r=step('install-playwright',[str(python),'-m','pip','install','--disable-pip-version-check','--retries','1','--timeout','15',PIN],180)
        if r['exit_code']!=0:return finish(r['reason'])
        result=check_runtime(python,out,'after-playwright');report['checks'].append(result)
        if result['status']=='READY':
            marker.unlink(missing_ok=True);return finish('REPAIRED_PLAYWRIGHT','READY')
    r=step('install-chromium',[str(python),'-m','playwright','install','chromium'],180)
    if r['exit_code']!=0:return finish(r['reason'])
    result=check_runtime(python,out,'after-chromium');report['checks'].append(result)
    if result['status']=='READY':
        marker.unlink(missing_ok=True);return finish('REPAIRED_BROWSER','READY')
    return finish(result['reason'])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--probe',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--offline',action='store_true')
    p.add_argument('--retry-browser',action='store_true')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.probe:
        print(json.dumps(probe()));return 0
    out=a.out or ROOT/'reports'/('browser-setup-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
    result,_=gate(out,not a.offline,a.retry_browser)
    print(result['status'],result['reason'],out/'environment.json')
    return 0 if result['status']=='READY' else 2
if __name__=='__main__':sys.exit(main())
