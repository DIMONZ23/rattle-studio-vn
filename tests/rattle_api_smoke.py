"""Real controlled Rattle proof HTTP smoke. --probe-only does not run Bazel proof."""
import json, os, socket, subprocess, tempfile, time, sys, shutil
from pathlib import Path
from urllib import request,error
ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure actual Rattle toolchain")
expected_sha=os.environ["RATTLE_STUDIO_RATTLE_SHA256"].lower()
expected_stage=os.environ["RATTLE_STUDIO_RATTLE_STAGE"]
passed=0
results=[]
def check(name,condition):
    global passed
    if not condition:raise AssertionError(name)
    passed+=1
    print("PASS",name,flush=True)
with tempfile.TemporaryDirectory(prefix="rattle-proof-http-") as d:
    root=Path(d)
    for name in ("rattle-lib-good","rattle-lib-bad"):
        shutil.copytree(ROOT/"tests/fixtures"/name,root/name)
    (root/"empty").mkdir()
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token=None
    def call(path,method="GET",data=None,authorized=True,timeout=30):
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
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            code,avail=call("/api/rattle/engine")
            print("actual compiler probe",json.dumps(avail),flush=True)
            check("actual compiler fingerprint and stage",code==200 and avail["ready"] and avail["compilerSha"]==expected_sha and avail["stage"]==expected_stage)
            check("unauthorized Rattle proof blocked",call("/api/proofs/rattle","POST",{"workspace":"rattle-lib-good"},authorized=False)[0]==401)
            check("invalid traversal rejected",call("/api/proofs/rattle","POST",{"workspace":"../outside"})[0]==400)
            check("missing main library source rejected",call("/api/proofs/rattle","POST",{"workspace":"empty"})[0]==400)
            if "--probe-only" not in sys.argv:
                timeout=int(os.getenv("RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS","1800"))+60
                for name,want in [("rattle-lib-good","CheckedLibrary"),("rattle-lib-bad","Rejected")]:
                    status,result=call("/api/proofs/rattle","POST",{"workspace":name},timeout=timeout)
                    results.append(result)
                    print(name,json.dumps(result,ensure_ascii=False),flush=True)
                    check(name+" "+want,status==200 and result["status"]==want and result["scope"]=="whole-library" and result["compilerSha"]==expected_sha and result["stage"]==expected_stage)
                    if want=="CheckedLibrary":
                        check("actual theorem and typing SHA hashes",all(len(result.get(k) or "")==64 for k in ["theoremSha","typingSha","sourceSha"]) and result["exitCode"]==0)
                    else:
                        check("wrong postcondition rejected by proof checker",result["exitCode"]!=0 and result["detail"])
                check("different user source fingerprints",results[0]["sourceSha"]!=results[1]["sourceSha"])
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/rattle-proof-http-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
print(f"RATTLE HTTP TOTAL {passed} PASS {passed} FAIL 0",flush=True)
