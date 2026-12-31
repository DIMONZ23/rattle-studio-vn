
"""Real finite-domain conformance via API, 65,536 pairs per language, no self-reported passes."""
import hashlib,json,os,socket,subprocess,tempfile,time
from pathlib import Path
from urllib import request,error
ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
passed=0
results=[]
def check(label,condition):
    global passed
    if not condition: raise AssertionError(label)
    passed+=1
    print("PASS",label,flush=True)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix="rattle-conformance-http-") as d:
    root=Path(d)
    with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token=None
    def call(path,method="GET",data=None,authorized=True,timeout=180):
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
                    status,session=call("/api/session",authorized=False)
                    if status==200:token=session["token"];break
                except OSError: pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            create="/api/editor/project";endpoint="/api/conformance/check"
            payload=lambda lang,workspace="example":{"workspace":workspace,"language":lang}
            query=lambda lang,workspace="example":f"/api/conformance/source?workspace={workspace}&language={lang}"
            check("authorization before runtime execution",call(endpoint,"POST",payload("javascript"),authorized=False)[0]==401)
            check("unsupported language",call(endpoint,"POST",payload("shell"))[0]==400)
            check("workspace traversal rejected",call(endpoint,"POST",payload("python","../escape"))[0]==400)
            check("missing workspace",call(endpoint,"POST",payload("python","missing"))[0]==404)
            check("create conformance template",call(create,"POST",{"name":"example","template":"conformance"})[0]==201)
            check("six exact files",len(list((root/"example").rglob("*.*")))==6)
            check("duplicate template blocked",call(create,"POST",{"name":"example","template":"loop"})[0]==409)
            expected_model="75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346"
            check("model is exact proved-source snapshot",call("/api/rattle/source?workspace=example")[1]["sourceSha"]==expected_model)
            if not os.environ.get("RATTLE_STUDIO_RATTLE_ROOT"): raise RuntimeError("Configure real Rattle reference proof")
            status,model=call("/api/proofs/rattle","POST",{"workspace":"example"},timeout=1860)
            check("actual reference Rattle proof",status==200 and model["status"]=="CheckedLibrary" and model["sourceSha"]==expected_model and len(model["theoremSha"])==64)
            results.append({"referenceProof":model})
            for lang,filename in [("javascript","implementation.mjs"),("python","implementation.py"),("csharp","implementation.cs")]:
                path=root/"example"/filename
                original=path.read_bytes()
                source={"path":filename,"sha256":sha(path)}
                check(lang+" embedded source exact",original==(ROOT/"tests/fixtures/conformance-good"/filename).read_bytes())
                check(lang+" source inspection",call(query(lang))==(200,source))
                status,result=call(endpoint,"POST",payload(lang))
                results.append(result);print(lang,json.dumps(result),flush=True)
                check(lang+" complete domain",status==200 and result["status"]=="MatchedFiniteDomain" and result["expectedPairs"]==65536 and result["checkedPairs"]==65536 and result["mismatches"]==0)
                check(lang+" source/harness/result bound",result["source"]==source and result["modelSourceSha"]==expected_model and len(result["harnessSha"])==64 and len(result["outputSha"])==64 and result["runtimeVersion"] and result["exitCode"]==0)
                wrong=original.replace({"javascript":b"result += 1;","python":b"result += 1","csharp":b"result++;"}[lang],{"javascript":b"result += 0;","python":b"result += 0","csharp":b"result+=0;"}[lang])
                assert wrong!=original
                path.write_bytes(wrong)
                check(lang+" change invalidates previous fingerprint",call(query(lang))[1]["sha256"]!=source["sha256"])
                status,result=call(endpoint,"POST",payload(lang))
                results.append(result);print(lang+" wrong",json.dumps(result),flush=True)
                check(lang+" wrong exact counterexample",status==200 and result["status"]=="Mismatch" and result["checkedPairs"]==65536 and result["mismatches"]==32640 and result["counterexample"]=={"base":0,"delta":1,"expected":1,"actual":"0"})
                path.write_bytes(original)
                check(lang+" restored source exact",call(query(lang))==(200,source))
            path=root/"example"/"implementation.mjs";original=path.read_bytes()
            try:
                path.write_bytes(b"export function iterativeAdd(a,b){return a+b;}\n")
                status,result=call(endpoint,"POST",payload("javascript"))
                results.append(result)
                check("invalid-domain behavior mismatch",status==200 and result["status"]=="Mismatch" and result["mismatches"]==32640 and result["counterexample"]=={"base":1,"delta":255,"expected":None,"actual":"256"})
                path.write_bytes(b"process.exit(0); export function iterativeAdd(a,b){return 0;}\n")
                status,result=call(endpoint,"POST",payload("javascript"))
                check("exit zero without results never passes",status==200 and result["status"]=="NoEvidence" and result["checkedPairs"]==0)
                path.write_bytes(b"export function iterativeAdd(a,b){throw Error('deliberate failure');}\n")
                status,result=call(endpoint,"POST",payload("javascript"))
                check("runtime exception not proof or mismatch",status==200 and result["status"]=="ExecutionFailed" and result["checkedPairs"]==0)
            finally:path.write_bytes(original)
            check("missing implementation rejected",call(create,"POST",{"name":"empty"})[0]==201 and call(endpoint,"POST",payload("python","empty"))[0]==404)
            check("no staging directories exposed",not list(root.glob(".rattle-studio-create-*")))
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/framework-conformance-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
print(f"FRAMEWORK CONFORMANCE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
