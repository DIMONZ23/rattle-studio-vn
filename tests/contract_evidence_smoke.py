
"""Actual combined proof + runtime replay, with independent evidence digest."""
import concurrent.futures,hashlib,json,os,socket,subprocess,tempfile,time
from pathlib import Path
from urllib import request,error
ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
passed=0
results=[]
def check(label,condition):
    global passed
    if not condition:raise AssertionError(label)
    passed+=1;print("PASS",label,flush=True)
def stable_id(result):
    p=result["modelProof"];r=result["runtimeTest"]
    stable={"schemaVersion":1,"contract":r["contract"],"language":r["language"],"scope":p["scope"],"modelSourceSha":p["sourceSha"],
        "compilerSha":p["compilerSha"],"stage":p["stage"],"pin":p["upstreamPin"],"theoremSha":p["theoremSha"],"typingSha":p["typingSha"],
        "implementationPath":r["source"]["path"],"implementationSha":r["source"]["sha256"],"harnessSha":r["harnessSha"],
        "runtimeVersion":r["runtimeVersion"],"outputSha":r["outputSha"],"checkedPairs":r["checkedPairs"],"mismatches":r["mismatches"]}
    return hashlib.sha256(json.dumps(stable,separators=(",",":"),ensure_ascii=True).encode("utf8")).hexdigest()
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure actual Rattle")
with tempfile.TemporaryDirectory(prefix="rattle-contract-evidence-") as d:
    root=Path(d)
    with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}";token=None
    def call(path,method="GET",data=None,authorized=True,timeout=1860):
        headers={}
        if token and authorized:headers["X-Rattle-Session"]=token
        if data is not None:headers["Content-Type"]="application/json"
        req=request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers=headers)
        try:response=opener.open(req,timeout=timeout)
        except error.HTTPError as exc:response=exc
        with response:
            raw=response.read()
            return response.code,json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root)),stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    status,session=call("/api/session",authorized=False,timeout=2)
                    if status==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            endpoint="/api/contracts/check"
            query="/api/contracts/source?workspace=combined&language=javascript"
            params=lambda expected=None,lang="javascript",workspace="combined":{"workspace":workspace,"language":lang,"expectedEvidenceId":expected}
            check("auth before combined run",call(endpoint,"POST",params(),authorized=False)[0]==401)
            check("inspect auth",call(query,authorized=False)[0]==401)
            check("invalid expected digest rejected",call(endpoint,"POST",params("fake"))[0]==400)
            check("unsupported language rejected",call(endpoint,"POST",params(lang="shell"))[0]==400)
            check("traversal rejected",call(endpoint,"POST",params(workspace="../escape"))[0]==400)
            check("create combined template",call("/api/editor/project","POST",{"name":"combined","template":"conformance"})[0]==201)
            model=root/"combined/proofs/Invariants.antt";implementation=root/"combined/implementation.mjs"
            original_model=model.read_bytes();original_impl=implementation.read_bytes()
            original_sources=call(query)[1]
            check("inspect exact snapshots",original_sources["modelSourceSha"]=="75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346" and original_sources["implementation"]["sha256"]==hashlib.sha256(original_impl).hexdigest())
            try:
                model.write_bytes(original_model+b"\n")
                status,r=call(endpoint,"POST",params());results.append(r)
                check("wrong model does not execute proof or runtime",status==200 and r["status"]=="ReferenceModelMismatch" and r["modelProof"] is None and r["runtimeTest"] is None and r["evidenceId"] is None)
                model.write_bytes(original_model)
                status,r=call(endpoint,"POST",params());results.append(r)
                check("actual combined proof and runtime",status==200 and r["status"]=="ReferenceProofAndRuntimeMatch" and r["modelProof"]["status"]=="CheckedLibrary" and r["runtimeTest"]["status"]=="MatchedFiniteDomain" and r["runtimeTest"]["checkedPairs"]==65536)
                check("snapshot identities and stable evidence ID independently computed",r["before"]==r["after"]==original_sources and r["evidenceId"]==stable_id(r) and len(r["evidenceId"])==64)
                evidence=r["evidenceId"];print("evidenceId",evidence,flush=True)
                status,r=call(endpoint,"POST",params(evidence));results.append(r)
                check("fresh actual replay same digest",status==200 and r["status"]=="ReferenceProofAndRuntimeMatch" and r["replayStatus"]=="Matched" and r["evidenceId"]==evidence and r["modelProof"]["target"]!=results[-2]["modelProof"]["target"] and r["evidenceId"]==stable_id(r))
                implementation.write_bytes(original_impl+b"\n// same behavior, different bytes\n")
                status,r=call(endpoint,"POST",params(evidence));results.append(r)
                check("changed but correct implementation has different replay identity",status==200 and r["status"]=="ReferenceProofAndRuntimeMatch" and r["replayStatus"]=="Different" and r["evidenceId"]!=evidence and r["evidenceId"]==stable_id(r))
                implementation.write_bytes(original_impl.replace(b"result += 1;",b"result += 0;"))
                status,r=call(endpoint,"POST",params(evidence));results.append(r)
                check("model proof does not mask runtime counterexample",status==200 and r["status"]=="RuntimeMismatch" and r["modelProof"]["status"]=="CheckedLibrary" and r["runtimeTest"]["counterexample"]["base"]==0 and r["runtimeTest"]["counterexample"]["delta"]==1 and r["evidenceId"] is None and r["replayStatus"]=="NoCompleteEvidence")
                implementation.write_bytes(b"process.exit(0); export function iterativeAdd(a,b){return 0;}\n")
                status,r=call(endpoint,"POST",params(evidence));results.append(r)
                check("missing runtime output cannot create combined evidence",status==200 and r["status"]=="RuntimeNotEstablished" and r["runtimeTest"]["status"]=="NoEvidence" and r["evidenceId"] is None)
                implementation.write_bytes(original_impl)
                # Run on real engine; confirm combined gate is held before changing captured implementation.
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    pending=pool.submit(call,endpoint,"POST",params(evidence))
                    time.sleep(1)
                    code,busy=call(endpoint,"POST",params(evidence),timeout=20)
                    check("combined concurrent run blocked",code==429 and busy["status"]=="Busy")
                    implementation.write_bytes(original_impl+b"\n// changed during model proof\n")
                    status,r=pending.result();results.append(r)
                    check("source modification mid-proof cannot create combined evidence",status==200 and r["status"]=="SourcesChanged" and r["evidenceId"] is None and r["runtimeTest"] is None)
                implementation.write_bytes(original_impl)
                check("current source identities restored",call(query)[1]==original_sources)
            finally:
                model.write_bytes(original_model);implementation.write_bytes(original_impl)
            print(f"CONTRACT EVIDENCE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/contract-evidence-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
