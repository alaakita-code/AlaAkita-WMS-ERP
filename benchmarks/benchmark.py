"""Reproducible synthetic benchmark: no network, no production system."""
from __future__ import annotations
import argparse, collections, csv, datetime as dt, hashlib, json, math, os, platform, re, shutil, sqlite3, statistics, sys, tempfile, time
from pathlib import Path
from contextlib import closing

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"lab"))
import pipeline, workflow
HEADER=("transaction_id","date","site","sku","direction","quantity")
KINDS=("READY","HISTORY_DUPLICATE","BATCH_DUPLICATE","INVALID","CONFLICT")
SIZES=(10,100,1000)

def require(condition, message):
    if not condition: raise AssertionError(message)

def row(i,prefix="NEW"):
    return (f"{prefix}-{i:06d}","2026-01-01",f"SITE-{i%12:02d}",f"SKU-{i%30:02d}","IN" if i%2 else "OUT",str(1+i%99))

def fixture(n):
    require(n in SIZES,"unsupported input size")
    history=[row(i,"HIST") for i in range(n*2)]
    current=[];labels=[];queue=[]
    # Assign labels from construction, before implementations run.
    for i in range(n//10):
        fresh=[row(i*7+j) for j in range(7)]
        current.extend(fresh);labels.extend(["READY"]*7);queue.extend(fresh)
        current.extend(history[i*2:i*2+2]);labels.extend(["HISTORY_DUPLICATE"]*2)
        current.append(fresh[0]);labels.append("BATCH_DUPLICATE")
    return history,current,labels,sorted(queue,key=lambda r:(r[1],r[0]))

def expected(current,labels,queue):
    counts={k:labels.count(k) for k in KINDS}
    return {"status":"HOLD" if counts["INVALID"] or counts["CONFLICT"] else "READY" if queue else "EMPTY",
            "counts":counts,"queue":queue,"results":[{"status":s,"row":r} for r,s in zip(current,labels)]}

def valid_ref(r):
    if len(r)!=6:return False
    i,d,s,k,t,q=r
    if any(re.fullmatch("[A-Z0-9_-]{1,40}",x) is None for x in (i,s,k)):return False
    if not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}",d):return False
    try:
        if dt.date.fromisoformat(d).year<1900:return False
    except ValueError:return False
    return t in ("IN","OUT") and re.fullmatch("[1-9][0-9]{0,5}",q) is not None

def scan_reference(current,history):
    # Deliberately linear, models a simple search strategy, NOT human input time.
    historical=[];fresh=[];labels=[]
    for r in history:
        if not valid_ref(r) or any(x[0]==r[0] for x in historical):raise ValueError("invalid history")
        historical.append(r)
    for r in current:
        if not valid_ref(r):labels.append("INVALID");continue
        h=next((x for x in historical if x[0]==r[0]),None)
        f=next((x for x in fresh if x[0]==r[0]),None) if h is None else None
        if h is not None:labels.append("HISTORY_DUPLICATE" if h==r else "CONFLICT")
        elif f is not None:labels.append("BATCH_DUPLICATE" if f==r else "CONFLICT")
        else:fresh.append(r);labels.append("READY")
    return expected(current,labels,sorted(fresh,key=lambda r:(r[1],r[0])))

def write_csv(path,records):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(HEADER);w.writerows(records)
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def timed(fn):
    start=time.perf_counter_ns();cpu=time.process_time_ns();out=fn()
    return out,{"wall_seconds":(time.perf_counter_ns()-start)/1e9,"cpu_seconds":(time.process_time_ns()-cpu)/1e9}

def data_snapshot(db):
    # Independent read-only query rather than relying on workflow summary.
    with closing(sqlite3.connect(db)) as con:
        return sorted(con.execute("SELECT transaction_id,date,site,sku,direction,quantity FROM ledger").fetchall())

def audit_counts(db):
    with closing(sqlite3.connect(db)) as con:return dict(con.execute("SELECT event,count(*) FROM audit GROUP BY event").fetchall())

def check_ledger(db,rows):
    require(data_snapshot(db)==sorted(rows),"ledger contents mismatch")

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("expected rejection did not occur")

def run_workflow(n,folder,history,current,queue):
    with tempfile.TemporaryDirectory(prefix="wms-bench-") as tmp:
        db=Path(tmp)/"mock.db";history_file=folder/"history.csv";source=folder/"source.csv"
        _,initial=timed(lambda:workflow.init(db,history_file));check_ledger(db,history)
        p,prep=timed(lambda:workflow.prepare(db,source))
        require(p["status"]=="READY" and [tuple(r) for r in p["queue"]]==queue,"prepare oracle")
        reject(lambda:workflow.execute(db,p["id"]))
        check_ledger(db,history)
        a,approval=timed(lambda:workflow.approve(db,p["id"],p["approval_sha256"]))
        require(a["status"]=="APPROVED","approve oracle")
        e,execution=timed(lambda:workflow.execute(db,p["id"]))
        require(e["status"]=="COMPLETED" and e["posted"]==len(queue),"execute oracle")
        check_ledger(db,history+queue)
        require({c["transaction_id"] for c in e["checkpoints"]}=={x[0] for x in queue},"checkpoint oracle")
        counts=audit_counts(db)
        require(counts.get("APPROVE")==1 and counts.get("CHECKPOINT")==len(queue),"audit oracle")
        replay=workflow.prepare(db,source)
        require(replay["id"]==p["id"] and workflow.execute(db,p["id"])["status"]=="COMPLETED","replay state")
        check_ledger(db,history+queue)
        require(audit_counts(db).get("CHECKPOINT")==len(queue),"replay checkpoint changed")
        seconds=sum(x["wall_seconds"] for x in (prep,approval,execution))
        return {"status":"PASS","initialization":initial,"prepare":prep,"simulated_approve":approval,"execute":execution,
                "measured_phase_wall_seconds":seconds,"new_transactions_per_execution_second":len(queue)/execution["wall_seconds"],
                "ledger_rows":len(history)+len(queue),"new_transactions":len(queue),"approval_events":counts["APPROVE"],
                "checkpoint_events":counts["CHECKPOINT"],"replay_unchanged":True,"unapproved_rejected":True,
                "human_seconds":None,"human_approval_time":None}

def negative_cases(folder):
    history,current,labels,queue=fixture(10)
    cases=[]
    for name,modified,lab in [
        ("CONFLICT",list(current)+[tuple(list(history[0][:-1])+["999999"])],labels+["CONFLICT"]),
        ("INVALID",list(current)+[row(999)[:-1]+("0",)],labels+["INVALID"])]:
        want=expected(modified,lab,queue)
        require(pipeline.classify(modified,history)==want and scan_reference(modified,history)==want,name+" classification")
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"mock.db";hp=folder/(name+"-history.csv");sp=folder/(name+"-source.csv")
            write_csv(hp,history);write_csv(sp,modified);workflow.init(db,hp)
            p=workflow.prepare(db,sp)
            require(p["status"]=="HOLD" and not p["queue"],name+" hold")
            reject(lambda:workflow.approve(db,p["id"],p["approval_sha256"]))
            reject(lambda:workflow.execute(db,p["id"]))
            check_ledger(db,history)
        cases.append({"name":name,"status":"PASS","ledger_unchanged":True})
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"mock.db";hp=folder/"recovery-history.csv";sp=folder/"recovery-source.csv"
        write_csv(hp,history);write_csv(sp,current);workflow.init(db,hp);p=workflow.prepare(db,sp)
        workflow.approve(db,p["id"],p["approval_sha256"])
        q=workflow.execute(db,p["id"],fail_after=3)
        require(q["status"]=="PAUSED","injection pause");check_ledger(db,history+queue[:3])
        workflow.control(db,False);q=workflow.execute(db,p["id"]);require(q["status"]=="PAUSED","stop did not pause")
        check_ledger(db,history+queue[:3])
        workflow.control(db,True);q=workflow.execute(db,p["id"])
        require(q["status"]=="COMPLETED" and len(q["checkpoints"])==len(queue),"resume state")
        check_ledger(db,history+queue)
        require(audit_counts(db).get("CHECKPOINT")==len(queue),"resume duplicated checkpoint")
    cases += [{"name":"INTERRUPT_RESUME","status":"PASS"},{"name":"STOP_RESUME","status":"PASS"}]
    return cases

def preflight():
    # Small standard-library workload; no installs; check available disk.
    disk=shutil.disk_usage(ROOT).free
    snapshot={"python":platform.python_version(),"os":platform.system(),"cpu_count_visible":os.cpu_count(),
              "disk_free_mib":round(disk/2**20,1),"minimum_disk_mib":64,"network_required":False,"cost":"no paid services"}
    if platform.system()=="Linux":
        try:
            vals={line.split(":")[0]:line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines() if ":" in line and len(line.split())>1}
            snapshot["host_available_ram_mib"]=round(int(vals["MemAvailable"])/1024,1)
        except (OSError,KeyError,ValueError):pass
    snapshot["status"]="READY" if sys.version_info>=(3,10) and disk>=64*2**20 else "HOLD"
    return snapshot

def peak_rss():
    try:
        import resource
        v=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(v/(2**20 if platform.system()=="Darwin" else 1024),2)
    except ImportError:return None

def run(out,sizes=SIZES,trials=5):
    out.mkdir(parents=True,exist_ok=False)
    report={"status":"HOLD","scope":"synthetic local comparison; no real ERP or human-time measurements",
            "environment":preflight(),"classification_trials":trials,"samples":[],"controls":[],
            "human_time":"NOT RUN","real_erp":"HOLD","decision":"OBSERVE"}
    code=2
    try:
        if report["environment"]["status"]!="READY":return code
        for n in sizes:
            folder=out/f"input-{n}";folder.mkdir()
            history,current,labels,queue=fixture(n);want=expected(current,labels,queue)
            write_csv(folder/"history.csv",history);write_csv(folder/"source.csv",current)
            (folder/"oracle.json").write_text(json.dumps(want,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            methods={"scan":scan_reference,"indexed":pipeline.classify};metrics={k:[] for k in methods}
            for i in range(trials):
                for k in (("scan","indexed") if i%2==0 else ("indexed","scan")):
                    got,m=timed(lambda:methods[k](current,history));require(got==want,k+" oracle mismatch")
                    metrics[k].append(m)
            sample={"source_rows":n,"history_rows":len(history),"expected_counts":want["counts"],
                    "hashes":{x:hashfile(folder/x) for x in ("history.csv","source.csv","oracle.json")},
                    "classify":{k:{"trials":v,"median_wall_seconds":statistics.median(m["wall_seconds"] for m in v),
                                    "median_cpu_seconds":statistics.median(m["cpu_seconds"] for m in v)} for k,v in metrics.items()}}
            sample["workflow"]=run_workflow(n,folder,history,current,queue);report["samples"].append(sample)
            print(f"{n} rows: PASS | workflow phases {sample['workflow']['measured_phase_wall_seconds']:.3f}s",flush=True)
        controls_dir=out/"controls";controls_dir.mkdir()
        report["controls"]=negative_cases(controls_dir)
        report["status"]="PASS";code=0
    except KeyboardInterrupt:
        report["status"]="HOLD";report["reason"]="interrupted";code=2
    except Exception as e:
        report["status"]="FAILED";report["reason"]=f"{type(e).__name__}: {e}";code=1
    finally:
        report["process_peak_rss_mib"]=peak_rss();report["peak_rss_scope"]="whole process lifetime, includes harness; unavailable if null"
        report["exit_code"]=code
        (out/"benchmark.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        with (out/"benchmark.csv").open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f);w.writerow(["source_rows","history_rows","ready","scan_median_s","indexed_median_s","prepare_s","simulated_approve_s","execute_s","measured_phase_s","new_tx_per_execution_s"])
            for s in report["samples"]:
                q=s["workflow"];w.writerow([s["source_rows"],s["history_rows"],s["expected_counts"]["READY"],s["classify"]["scan"]["median_wall_seconds"],s["classify"]["indexed"]["median_wall_seconds"],q["prepare"]["wall_seconds"],q["simulated_approve"]["wall_seconds"],q["execute"]["wall_seconds"],q["measured_phase_wall_seconds"],q["new_transactions_per_execution_second"]])
        print(f"{report['status']} | exit {code} | {out.relative_to(ROOT)}/benchmark.json",flush=True)
    return code

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--quick",action="store_true",help="10-row smoke + controls, not full benchmark");a=p.parse_args()
    sys.exit(run(ROOT/"reports"/("benchmark-"+dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S-%f")),(10,) if a.quick else SIZES))
