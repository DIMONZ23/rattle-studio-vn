"""Actual isolated batch proof/runtime regression and optional paired benchmark."""
import argparse, concurrent.futures, hashlib, json, os, socket, statistics
import subprocess, tempfile, time
from pathlib import Path
from urllib import request,error

ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
CONTRACT="interval-overlap-nibble-v1"
LANGUAGES=("javascript","python","csharp")
OPENER=request.build_opener(request.ProxyHandler({}))
parser=argparse.ArgumentParser()
parser.add_argument("--benchmark",type=int,default=0,choices=(0,3,5,7))
parser.add_argument("--output",type=Path)
args=parser.parse_args()
if args.benchmark and not args.output:parser.error("benchmark requires an output path")
if args.output and args.output.exists():parser.error("output already exists")
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure actual Rattle")
passed=0
def check(label,condition):
    global passed
    if not condition:raise AssertionError(label)
    passed+=1; print("PASS",label,flush=True)

def digest(proof,runtime):
    data=dict(schemaVersion=1,contract=runtime["contract"],language=runtime["language"],scope=proof["scope"],
        modelSourceSha=proof["sourceSha"],compilerSha=proof["compilerSha"],stage=proof["stage"],pin=proof["upstreamPin"],
        theoremSha=proof["theoremSha"],typingSha=proof["typingSha"],implementationPath=runtime["source"]["path"],
        implementationSha=runtime["source"]["sha256"],harnessSha=runtime["harnessSha"],runtimeVersion=runtime["runtimeVersion"],
        outputSha=runtime["outputSha"],checkedPairs=runtime["checkedPairs"],mismatches=runtime["mismatches"])
    return hashlib.sha256(json.dumps(data,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()

with tempfile.TemporaryDirectory(prefix="rattle-multiruntime-") as d:
    root=Path(d)
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}";token=None
    def call(path,data=None,auth=True,timeout=2040):
        headers={"Content-Type":"application/json"}
        if auth and token:headers["X-Rattle-Session"]=token
        req=request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=headers)
        try:r=OPENER.open(req,timeout=timeout)
        except error.HTTPError as exc:r=exc
        with r:
            raw=r.read()
            return r.code,json.loads(raw) if raw and "json" in r.headers.get("Content-Type","") else None
    payload={"workspace":"interval","contract":CONTRACT}
    single="/api/contracts/check";batch="/api/contracts/batch"
    def assert_complete(r):
        assert r["status"]=="ReferenceProofAndRuntimeMatch",r["status"]
        assert r["proofInvocations"]==1 and r["modelProof"]["status"]=="CheckedLibrary"
        assert [row["language"] for row in r["runs"]]==list(LANGUAGES)
        for row in r["runs"]:
            runtime=row["runtimeTest"]
            assert runtime["status"]=="MatchedFiniteDomain" and runtime["checkedPairs"]==65536 and runtime["mismatches"]==0
            assert row["before"]==row["after"] and row["before"]["implementation"]==runtime["source"]
            assert row["evidenceId"]==digest(r["modelProof"],runtime)
        return {row["language"]:row["evidenceId"] for row in r["runs"]}
    targets=set()
    def record_target(proof):
        assert proof["target"] and proof["target"] not in targets
        targets.add(proof["target"])
    def serial_run():
        begin=time.perf_counter(); rows=[]
        for lang in LANGUAGES:
            status,r=call(single,dict(payload,language=lang))
            assert status==200 and r["status"]=="ReferenceProofAndRuntimeMatch"
            assert r["runtimeTest"]["checkedPairs"]==65536 and r["runtimeTest"]["mismatches"]==0
            assert r["evidenceId"]==digest(r["modelProof"],r["runtimeTest"])
            record_target(r["modelProof"]); rows.append(r)
        return (time.perf_counter()-begin)*1000,{r["language"]:r["evidenceId"] for r in rows}
    def batch_run():
        begin=time.perf_counter()
        status,r=call(batch,payload)
        elapsed=(time.perf_counter()-begin)*1000
        assert status==200
        ids=assert_complete(r);record_target(r["modelProof"])
        return elapsed,ids,r
    with tempfile.TemporaryFile() as log:
        proc=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root)),stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    status,session=call("/api/session",auth=False,timeout=2)
                    if status==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            check("batch requires local session",call(batch,payload,auth=False)[0]==401)
            check("unknown contract rejected",call(batch,dict(payload,contract="unknown"))[0]==400)
            check("create interval workspace",call("/api/editor/project",{"name":"interval","template":"interval"})[0]==201)
            check("create alternative model",call("/api/editor/project",{"name":"addition","template":"conformance"})[0]==201)
            status,r=call(batch,dict(payload,workspace="addition"))
            check("wrong model executes no proof or runtime",status==200 and r["status"]=="ReferenceModelMismatch" and r["proofInvocations"]==0 and all(row["evidenceId"] is None and row["runtimeTest"] is None for row in r["runs"]))
            path=root/"interval/implementation.py";original=path.read_bytes()
            path.unlink()
            try:check("missing one implementation refused before proof",call(batch,payload)[0]==404)
            finally:path.write_bytes(original)
            _,serial_ids=serial_run()
            check("three separate fresh proofs with complete runtime evidence",len(targets)==3 and len(set(serial_ids.values()))==3)
            _,batch_ids,r=batch_run()
            check("one fresh proof with three complete runtime results",len(targets)==4 and r["proofInvocations"]==1)
            check("three evidence IDs equal independent single checks",batch_ids==serial_ids)
            _,again_ids,again=batch_run()
            check("fresh batch replay never reuses proof target",len(targets)==5 and again_ids==serial_ids)
            source=root/"interval/implementation.mjs";original_js=source.read_bytes()
            # Change implementation without changing model: an actual mismatch with correct reference proof.
            try:
                source.write_bytes(b"export function overlapPacked(a,b) { return 0; }\n")
                status,r=call(batch,payload)
                check("real runtime mutant detected and all batch IDs withheld",status==200 and r["status"]=="RuntimeMismatch" and r["modelProof"]["status"]=="CheckedLibrary" and r["runs"][0]["runtimeTest"]["mismatches"]>0 and all(row["evidenceId"] is None for row in r["runs"]) and all(row["runtimeTest"] is not None for row in r["runs"]))
            finally:source.write_bytes(original_js)
            # A separate actual proof is active while a second request and source edit arrive.
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                future=ex.submit(call,batch,payload)
                busy=None
                for _ in range(18):
                    time.sleep(.25)
                    status,r=call(single,dict(payload,language="javascript"),timeout=2040)
                    if status==429:busy=r;break
                    # Never issue another proof if first batch unexpectedly completed.
                    if future.done():break
                try:
                    check("single and batch share the same busy gate",busy is not None and busy["status"]=="Busy")
                    path.write_bytes(original+b"\n# changed during proof\n")
                    status,r=future.result(timeout=2040)
                    check("mid-proof source edit invalidates entire batch",status==200 and r["status"]=="SourcesChanged" and all(row["evidenceId"] is None for row in r["runs"]))
                finally:path.write_bytes(original)
            _,restored_ids,_=batch_run()
            check("restored sources reproduce same evidence",restored_ids==serial_ids)
            print(f"MULTIRUNTIME TOTAL {passed} PASS {passed} FAIL 0",flush=True)
            if args.benchmark:
                # Warm process and Bazel dependency state. Each individual proof always uses a new target.
                # Alternate order across pairs; no concurrency and no claim about cold cache.
                pairs=[]
                for i in range(args.benchmark):
                    if i%2==0:
                        serial_ms,sids=serial_run();batch_ms,bids,_=batch_run()
                    else:
                        batch_ms,bids,_=batch_run();serial_ms,sids=serial_run()
                    assert sids==bids==serial_ids
                    pairs.append(dict(order="serial-first" if i%2==0 else "batch-first",serialMs=round(serial_ms,3),batchMs=round(batch_ms,3)))
                    print("BENCH",i+1,pairs[-1],flush=True)
                report=dict(schemaVersion=1,contract=CONTRACT,languages=list(LANGUAGES),
                    repetitions=args.benchmark,coldCache=False,serialProofInvocations=3,batchProofInvocations=1,
                    serialMedianMs=statistics.median([p["serialMs"] for p in pairs]),batchMedianMs=statistics.median([p["batchMs"] for p in pairs]),
                    pairs=pairs,evidenceIds=serial_ids,complete=True)
                with args.output.open("x",encoding="utf8") as f:json.dump(report,f,indent=2)
        finally:
            proc.terminate()
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=15)
