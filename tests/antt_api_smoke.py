"""Real local HTTP AnTT smoke; requires configured trusted native/WSL AnTT."""
import json, os, socket, subprocess, tempfile, time, urllib.error, urllib.request
from pathlib import Path

root=Path(__file__).resolve().parents[1]
binary=root/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
if not os.environ.get("RATTLE_STUDIO_ANTT_EXECUTABLE"):
    raise SystemExit("Configure RATTLE_STUDIO_ANTT_EXECUTABLE; no simulated proof.")
with socket.socket() as s:
    s.bind(("127.0.0.1",0)); port=s.getsockname()[1]
origin=f"http://127.0.0.1:{port}"; opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root/"tests/fixtures"))
token=None; passed=0
def call(path, method="GET", data=None, authorized=True):
    headers={}
    if authorized and token: headers["X-Rattle-Session"]=token
    if data is not None: headers["Content-Type"]="application/json"
    req=urllib.request.Request(origin+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers=headers)
    try: response=opener.open(req,timeout=30)
    except urllib.error.HTTPError as error: response=error
    with response:
        raw=response.read()
        return response.code, json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None
def check(name,value):
    global passed
    if not value: raise AssertionError(name)
    passed+=1; print("PASS",name,flush=True)
with tempfile.TemporaryDirectory(prefix="rattle-proof-api-") as tmp:
    with (Path(tmp)/"api.log").open("w",encoding="utf-8") as log:
        p=subprocess.Popen(["dotnet",str(binary)],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    code,health=call("/api/health",authorized=False)
                    if code==200:break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("API not ready")
            check("full Rattle compiler not claimed",health["formalVerification"]=="unavailable")
            code,session=call("/api/session",authorized=False);token=session["token"]
            code,engine=call("/api/engine")
            check("AnTT ready through real API",code==200 and engine["anTTReady"] and not engine["rattleCompilerReady"])
            check("proof unauthorized rejected",call("/api/proofs/check","POST",{"workspace":"antt-good","file":"Lib.antt"},authorized=False)[0]==401)
            for workspace,expected in [("antt-good","AcceptedClean"),("antt-bad","Rejected"),("antt-hole","Rejected")]:
                code,result=call("/api/proofs/check","POST",{"workspace":workspace,"file":"Lib.antt"})
                assessment=result["assessment"]
                check(f"proof {workspace} returns {expected}",code==200 and assessment["status"]==expected and (result["exitCode"]==0 if expected=="AcceptedClean" else result["exitCode"]==1))
                if workspace=="antt-good":check("proof metrics originate in report",result["metrics"]["kernelSteps"]>0 and assessment["trustClean"])
                if workspace=="antt-bad":check("source diagnostic position",any(d["kind"]=="TypeMismatch" and d["line"]==2 and d["column"]==16 for d in assessment["diagnostics"]))
            check("proof path traversal rejected",call("/api/proofs/check","POST",{"workspace":"antt-good","file":"../antt-bad/Lib.antt"})[0]==400)
            check("non-AntT file rejected",call("/api/proofs/check","POST",{"workspace":"antt-good","file":"antt-project.json"})[0]==400)
            print(f"ANTT HTTP TOTAL {passed} PASS {passed} FAIL 0")
        finally:
            p.terminate()
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:p.kill();p.wait()
