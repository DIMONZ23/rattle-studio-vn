"""Real AnTT no-cache vs private warm cache benchmark; run inside Linux with trusted checker.
This is a synthetic checker benchmark, not a Rattle compiler or production benchmark.
"""
import argparse, json, os, pathlib, re, statistics, subprocess, tempfile, time

p=argparse.ArgumentParser()
p.add_argument("antt",type=pathlib.Path)
p.add_argument("--count",type=int,default=1000)
p.add_argument("--repeats",type=int,default=5)
args=p.parse_args()
if not args.antt.is_absolute() or not args.antt.is_file() or not 1<=args.count<=10000 or not 2<=args.repeats<=10:
    raise SystemExit("Absolute real checker path and bounded fixture parameters required")
with tempfile.TemporaryDirectory(prefix="rattle-antt-bench-") as tmp:
    root=pathlib.Path(tmp); project=root/"project"; project.mkdir(); cache=root/"cache"; cache.mkdir()
    (project/"antt-project.json").write_text('{"name":"bench","src":"."}\n',encoding="utf-8",newline="\n")
    source=project/"Lib.antt"
    good="\n".join(f"pub id{i} : (A : Type 0) → A → A\nid{i} A x = x" for i in range(args.count))+"\n"
    source.write_text(good,encoding="utf-8",newline="\n")
    env=dict(os.environ,ANTT_CACHE_DIR=str(cache),TERM="dumb")
    def run(cache_enabled,valid):
        command=[str(args.antt),"check","-j","1","--process-memory","1GiB"]
        if not cache_enabled:command.append("--no-cache")
        command.append(str(source)); started=time.perf_counter()
        result=subprocess.run(command,env=env,capture_output=True,text=True,timeout=90)
        elapsed=time.perf_counter()-started
        text=result.stdout+"\n"+result.stderr
        if valid:
            if result.returncode!=0 or not re.search(fr"{args.count} declaration\(s\) admitted, 0 rejected, 0 with holes",text):
                raise RuntimeError(f"unexpected valid result {result.returncode}: {text[-4000:]}")
        elif result.returncode!=1 or "TypeMismatch" not in text:
            raise RuntimeError(f"cache did not reject modified invalid source {result.returncode}: {text[-4000:]}")
        return round(elapsed*1000,3)
    cold=run(True,True)
    uncached=[];warm=[]
    for _ in range(args.repeats):
        uncached.append(run(False,True));warm.append(run(True,True))
    # Prove a previous accepted cache cannot mask this intentionally invalid edit.
    source.write_text(good.replace(f"id{args.count-1} A x = x",f"id{args.count-1} A x = A"),encoding="utf-8",newline="\n")
    invalid=run(True,False)
    source.write_text(good,encoding="utf-8",newline="\n")
    restored=run(True,True)
    result={"fixture_declarations":args.count,"repeats":args.repeats,"private_cache_cold_ms":cold,
        "no_cache_ms":uncached,"warm_cache_ms":warm,"no_cache_median_ms":statistics.median(uncached),
        "warm_cache_median_ms":statistics.median(warm),"invalid_edit_rejected_ms":invalid,
        "restored_valid_accepted_ms":restored,"oracle":"all valid check runs accepted; modified invalid source rejected; restored source accepted",
        "scope":"synthetic trusted AnTT fixture, no Rattle compiler performance claim"}
    print(json.dumps(result,indent=2))
