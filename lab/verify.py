"""One invocation: preflight, regression, isolated HTTP suite and evidence."""
import datetime as dt
import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def main():
    if sys.version_info<(3,10):
        print("HOLD: Python 3.10+ required.");return 2
    if shutil.disk_usage(ROOT).free<20*1024*1024:
        print("HOLD: at least 20 MiB free for isolated test artifacts.");return 2
    from automation import run_suite, dump, render_report
    cfg=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
    if cfg!={"mode":"isolated_mock","python_min":"3.10","report_directory":"reports","production_submit":False}:
        print("HOLD: unexpected config; only isolated mock mode is permitted.");return 2
    parent=ROOT/"reports"
    if parent.is_symlink():
        print("HOLD: reports directory cannot be a symbolic link.");return 2
    parent.mkdir(exist_ok=True)
    out=parent/("run-"+dt.datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8])
    out.mkdir()
    try:
        p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests","-v"],cwd=ROOT,capture_output=True,text=True,encoding="utf-8",errors="backslashreplace",timeout=120)
        (out/"unit-tests.txt").write_text(p.stdout+p.stderr,encoding="utf-8")
        if p.returncode:
            raise RuntimeError("Regression tests failed. See unit-tests.txt")
        report=run_suite(out/"scenario")
        report["unit_regression"]="PASS"
        dump(out/"summary.json",report)
        print(f"{report['status']}: {report['passed']}/{len(report['cases'])} scenario cases; unit regression PASS")
        print(f"Report: {out/'scenario'/'report.html'}")
        return 0 if report["status"]=="VERIFIED" else 1
    except Exception as err:
        result={"status":"FAILED","passed":0,"cases":[{"id":"RUNNER","method":"RUNNER","status":"FAIL","detail":str(err)}]}
        dump(out/"summary.json",result);render_report(out,result)
        print(f"FAILED: {err}\nReport: {out/'report.html'}");return 1
if __name__=="__main__":sys.exit(main())
