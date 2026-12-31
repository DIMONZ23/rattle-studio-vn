"""Real interval reference proof and independent runtime conformance with contract selection."""
import hashlib,json,os,socket,subprocess,tempfile,time
from pathlib import Path
from urllib import request,error

ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
CONTRACT="interval-overlap-nibble-v1"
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
with tempfile.TemporaryDirectory(prefix="rattle-interval-") as d:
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
            # Independently enumerate mathematical interval validity and symmetry.
            valid=0
            for a in range(256):
                for b in range(256):
                    s1,e1=divmod(a,16);s2,e2=divmod(b,16)
                    if s1>e1 or s2>e2:continue
                    valid+=1
                    actual=len(set(range(s1,e1)) & set(range(s2,e2)))
                    assert actual==max(0,min(e1,e2)-max(s1,s2))
                    assert actual<=min(e1-s1,e2-s2)
            check("all 65536 pairs partition into 18496 valid and 47040 invalid",valid==18496 and 65536-valid==47040)
            end="/api/contracts/check"
            params=lambda lang="javascript",contract=CONTRACT,workspace="interval",expected=None:{"workspace":workspace,"language":lang,"contract":contract,"expectedEvidenceId":expected}
            check("combined contract requires session",call(end,"POST",params(),auth=False)[0]==401)
            check("unknown combined contract blocked",call(end,"POST",params(contract="unknown"))[0]==400)
            check("unknown standalone contract blocked",call("/api/conformance/check","POST",params(contract="unknown"))[0]==400)
            check("unknown source contract blocked",call("/api/conformance/source?workspace=interval&language=javascript&contract=unknown")[0]==400)
            check("create interval template",call("/api/editor/project","POST",{"name":"interval","template":"interval"})[0]==201)
            folder=root/"interval"
            fixture=ROOT/"tests/fixtures/interval-good"
            files=["src/lib.rt","proofs/Lib.antt","implementation.mjs","implementation.py","implementation.cs"]
            check("five exact fixture files",len(list(folder.rglob("*.*")))==5 and all((folder/f).read_bytes()==(fixture/f).read_bytes() for f in files))
            check("create alternate addition model",call("/api/editor/project","POST",{"name":"addition","template":"conformance"})[0]==201)
            status,wrong=call(end,"POST",params(workspace="addition"))
            check("interval cannot borrow addition proof",status==200 and wrong["status"]=="ReferenceModelMismatch" and wrong["modelProof"] is None and wrong["evidenceId"] is None)
            status,wrong=call(end,"POST",params(contract=ADD))
            check("addition cannot borrow interval proof",status==200 and wrong["status"]=="ReferenceModelMismatch" and wrong["modelProof"] is None and wrong["evidenceId"] is None)
            ids={}
            for lang,filename in [("javascript","implementation.mjs"),("python","implementation.py"),("csharp","implementation.cs")]:
                status,r=call(end,"POST",params(lang))
                results.append(r)
                if r["status"]!="ReferenceProofAndRuntimeMatch":print(json.dumps(r,ensure_ascii=True),flush=True)
                check(lang+" combined proof and runtime",status==200 and r["status"]=="ReferenceProofAndRuntimeMatch" and r["contract"]==CONTRACT and r["modelProof"]["status"]=="CheckedLibrary" and r["runtimeTest"]["checkedPairs"]==65536 and r["runtimeTest"]["mismatches"]==0)
                ids[lang]=r["evidenceId"]
                check(lang+" exact snapshot and digest",r["evidenceId"]==stable_id(r) and r["runtimeTest"]["source"]["sha256"]==hashlib.sha256((folder/filename).read_bytes()).hexdigest() and r["before"]==r["after"])
                print("EVIDENCE",lang,r["evidenceId"],flush=True)
            check("language evidence IDs distinct",len(set(ids.values()))==3)
            status,r=call(end,"POST",params(expected=ids["javascript"]));results.append(r)
            check("fresh interval replay exact",status==200 and r["replayStatus"]=="Matched" and r["evidenceId"]==ids["javascript"] and r["modelProof"]["target"]!=results[0]["modelProof"]["target"])
            status,r=call(end,"POST",params(expected=ids["python"]));results.append(r)
            check("different language evidence does not match",status==200 and r["replayStatus"]=="Different" and r["evidenceId"]==ids["javascript"])
            source=folder/"implementation.mjs";original=source.read_bytes()
            try:
                source.write_bytes(original.replace(b"x < e1",b"x <= e1"))
                status,r=call(end,"POST",params(expected=ids["javascript"]));results.append(r)
                check("mutant inclusive upper endpoint actual counterexample",status==200 and r["status"]=="RuntimeMismatch" and r["evidenceId"] is None and r["runtimeTest"]["counterexample"]=={"base":0,"delta":1,"expected":0,"actual":"1"})
                source.write_bytes(original.replace(b"return null;",b"return 0;"))
                status,r=call("/api/conformance/check","POST",params());results.append(r)
                check("invalid reversed endpoints mutant standalone",status==200 and r["status"]=="Mismatch" and r["mismatches"]==47040 and r["counterexample"]=={"base":0,"delta":16,"expected":None,"actual":"0"})
            finally:source.write_bytes(original)
            model=folder/"src/lib.rt";original_model=model.read_bytes()
            try:
                model.write_bytes(original_model.replace(b"hi - lo",b"0"))
                status,r=call("/api/proofs/rattle","POST",{"workspace":"interval"});results.append(r)
                check("incorrect interval model rejected by actual checker",status==200 and r["status"]=="Rejected" and "The hypotheses hold, and the goal fails" in r["detail"])
                status,r=call(end,"POST",params());results.append(r)
                check("changed model cannot create combined evidence",status==200 and r["status"]=="ReferenceModelMismatch" and r["evidenceId"] is None)
            finally:model.write_bytes(original_model)
            status,snapshot=call("/api/contracts/source?workspace=interval&language=javascript&contract="+CONTRACT)
            check("restored source fingerprint",status==200 and snapshot==results[0]["before"])
            print(f"INTERVAL CONTRACT TOTAL {passed} PASS {passed} FAIL 0",flush=True)
        finally:
            (ROOT/"artifacts").mkdir(exist_ok=True)
            (ROOT/"artifacts/interval-results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
