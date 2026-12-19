"""Only new release page, no re-run of verified ERP workflow."""
import datetime,json,subprocess,sys
from pathlib import Path
import browser_preflight as bp
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'reports'/('release-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f'));out.mkdir(parents=True)
    r={'scope':'release page only','status':'HOLD','checks':[]};code=2
    try:
        proc=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_release_page.py','-v'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=45)
        (out/'structure.log').write_text(proc.stdout+proc.stderr,encoding='utf-8')
        r['checks'].append({'name':'release-structure','status':'PASS' if proc.returncode==0 else 'FAILED'})
        if proc.returncode:r['status']='FAILED';code=1;return code
        env,python=bp.gate(out/'preflight',False,False)
        r['preflight']=env['status'];r['reason']=env.get('reason')
        if env['status']!='READY':
            # Reuse a sibling project's existing isolated interpreter, without changing it.
            for i,base in enumerate((ROOT.parent/'AlaAkita-WMS-ERP', ROOT.parent.parent/'AlaAkita-WMS-ERP')):
                existing=bp.venv_python(base/'.venv-browser')
                if existing.is_file():
                    fallback=bp.check_runtime(existing,out,f'existing-project-browser-{i}')
                    if fallback['status']=='READY':
                        python=existing;r['preflight']='READY';r['reason']='EXISTING_PROJECT_BROWSER';break
            if r['preflight']!='READY':return code
        proc=subprocess.run([str(python),'-B',str(ROOT/'tests/release_browser.py'),str(out/'browser')],cwd=ROOT,timeout=180)
        code=proc.returncode;r['status']='VERIFIED' if code==0 else 'HOLD' if code==2 else 'FAILED'
        r['checks'].append({'name':'release-browser','status':'PASS' if code==0 else r['status']})
    except Exception as e:r['status']='FAILED';r['reason']=type(e).__name__;code=1
    finally:
        r['exit_code']=code;(out/'verification.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
        print(f'{r["status"]} | exit {code} | {out.relative_to(ROOT).as_posix()}/verification.json')
    return code
if __name__=='__main__':sys.exit(main())
