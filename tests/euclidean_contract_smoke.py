"""Real Euclidean reference proof and independent runtime conformance with contract selection."""
import hashlib,json,os,socket,subprocess,tempfile,time
from pathlib import Path
from urllib import request,error

ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
CONTRACT="euclidean-divrem-u8-v1"
ADD="iterative-add-u8-v1"
passed=0;results=[]
def check(label,condition):
    global passed
    if not condition:raise AssertionError(label)
    passed+=1;print("PASS",label,flush=True)
def stable_id(result):
    p=result["modelProof"];r=result["runtimeTest"]
    obj={"schemaVersion":1,"contract":r["contract"],"language":r["language"],"scope":p["scope"],"modelSourceSha":p["sourceSha"],
         "compilerSha":p["compilerSha"],"stage":p["stage"],"pin":p["upstreamPin"],"theoremSha":p["theoremSha"],"typingSha":p["typingSha"],
         "implementationPath":r["source"]["path"],"implementationSha":r["source"]["sha256"],"harnessSha":r["harnessSha"],
         "runtimeVersion":r["runtimeVersion"],"outputSha":r["outputSha"],"checkedPairs":r["checkedPairs"],"mismatches":r["mismatches"]}
    return hashlib.sha256(json.dumps(obj,separators=(",",":"),ensure_ascii=True).encode("utf8")).hexdigest()
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure Rattle")
with tempfile.TemporaryDirectory(prefix="rattle-euclidean-") as d:
    root=Path(d)
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}";token=None
    def call(path,method="GET",data=None,auth=True,timeout=1860):
        headers={}
        if token and auth:headers["X-Rattle-Session"]=token
        if data is not None:headers["Content-Type"]="application/json"
        req=request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers=headers)
        try:r=opener.open(req,timeout=timeout)
        except error.HTTPError as exc:r=exc
        with r:
            raw=r.read()
            return r.code,json.loads(raw) if raw and "json" in r.headers.get("Content-Type","") else None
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
            end="/api/contracts/check"
            params=lambda lang="javascript",contract=CONTRACT,workspace="euclidean",expected=None:{"workspace":workspace,"language":lang,"contract":contract,"expectedEvidenceId":expected}
            check("combined contract requires session",call(end,"POST",params(),auth=False)[0]==401)
            check("unknown combined contract blocked",call(end,"POST",params(contract="unknown"))[0]==400)
            check("unknown standalone contract blocked",call("/api/conformance/check","POST",params(contract="unknown"))[0]==400)
            check("unknown source contract blocked",call("/api/conformance/source?workspace=euclidean&language=javascript&contract=unknown")[0]==400)
            check("create Euclidean template",call("/api/editor/project","POST",{"name":"euclidean","template":"division"})[0]==201)
            folder=root/"euclidean"
            fixture=ROOT/"tests/fixtures/euclidean-good"
            files=["src/lib.rt","proofs/Lib.antt","implementation.mjs","implementation.py","implementation.cs"]
            check("five exact fixture files",len(list(folder.rglob("*.*")))==5 and all((folder/f).read_bytes()==(fixture/f).read_bytes() for f in files))
            check("create alternate addition model",call("/api/editor/project","POST",{"name":"addition","template":"conformance"})[0]==201)
            status,wrong=call(end,"POST",params(workspace="addition"))
            check("division cannot borrow addition proof",status==200 and wrong["status"]=="ReferenceModelMismatch" and wrong["modelProof"] is None and wrong["evidenceId"] is None)
            status,wrong=call(end,"POST",params(contract=ADD))
            check("addition cannot borrow division proof",status==200 and wrong["status"]=="ReferenceModelMismatch" and wrong["modelProof"] is None and wrong["evidenceId"] is None)
            ids={}
            for lang,filename in [("javascript","implementation.mjs"),("python","implementation.py"),("csharp","implementation.cs")]:
                status,r=call(end,"POST",params(lang))
                results.append(r)
                check(lang+" combined proof and runtime",status==200 and r["status"]=="ReferenceProofAndRuntimeMatch" and r["contract"]==CONTRACT and r["modelProof"]["status"]=="CheckedLibrary" and r["runtimeTest"]["checkedPairs"]==65536 and r["runtimeTest"]["mismatches"]==0)
                ids[lang]=r["evidenceId"]
                check(lang+" exact snapshot and digest",r["evidenceId"]==stable_id(r) and r["runtimeTest"]["source"]["sha256"]==hashlib.sha256((folder/filename).read_bytes()).hexdigest() and r["before"]==r["after"])
                print("EVIDENCE",lang,r["evidenceId"],flush=True)
            check("language evidence IDs distinct",len(set(ids.values()))==3)
            status,r=call(end,"POST",params(expected=ids["javascript"]));results.append(r)
            check("fresh division replay exact",status==200 and r["replayStatus"]=="Matched" and r["evidenceId"]==ids["javascript"] and r["modelProof"]["target"]!=results[0]["modelProof"]["target"])
            status,r=call(end,"POST",params(expected=ids["python"]));results.append(r)
            check("different language evidence does not match",status==200 and r["replayStatus"]=="Different" and r["evidenceId"]==ids["javascript"])
            source=folder/"implementation.mjs";original=source.read_bytes()
            try:
                source.write_bytes(original.replace(b"quotient * 256",b"0 * 256"))
                status,r=call(end,"POST",params(expected=ids["javascript"]));results.append(r)
                check("mutant quotient actual counterexample",status==200 and r["status"]=="RuntimeMismatch" and r["evidenceId"] is None and r["runtimeTest"]["counterexample"]=={"base":1,"delta":1,"expected":256,"actual":"0"})
                source.write_bytes(original.replace(b"if (divisor === 0) return null;",b"if (divisor === 0) return 0;"))
                status,r=call("/api/conformance/check","POST",params());results.append(r)
                check("zero divisor mutant standalone",status==200 and r["status"]=="Mismatch" and r["mismatches"]==256 and r["counterexample"]=={"base":0,"delta":0,"expected":None,"actual":"0"})
            finally:source.write_bytes(original)
            model=folder/"src/lib.rt";original_model=model.read_bytes()
            try:
                model.write_bytes(original_model.replace(b"(numerator / divisor, numerator % divisor)",b"(0, numerator % divisor)"))
                status,r=call("/api/proofs/rattle","POST",{"workspace":"euclidean"});results.append(r)
                check("incorrect Euclidean model rejected by actual checker",status==200 and r["status"]=="Rejected" and "The hypotheses hold, and the goal fails" in r["detail"])
                status,r=call(end,"POST",params());results.append(r)
                check("changed model cannot create combined evidence",status==200 and r["status"]=="ReferenceModelMismatch" and r["evidenceId"] is None)
            finally:model.write_bytes(original_model)
            status,snapshot=call("/api/contracts/source?workspace=euclidean&language=javascript&contract="+CONTRACT)
            check("restored source fingerprint",status==200 and snapshot==results[0]["before"])
            print(f"EUCLIDEAN CONTRACT TOTAL {passed} PASS {passed} FAIL 0",flush=True)
        finally:
            (ROOT/"artifacts").mkdir(exist_ok=True)
            (ROOT/"artifacts/euclidean-results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
