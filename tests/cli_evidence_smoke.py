"""CLI entry point against a real isolated API. No private workspace or cached proof is used."""
import hashlib,json,os,socket,subprocess,tempfile,time,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib import request,error

ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
CONTRACT="euclidean-divrem-u8-v1"
ADD="iterative-add-u8-v1"
passed=0
def check(label,condition):
    global passed
    if not condition:raise AssertionError(label)
    passed+=1;print("PASS",label,flush=True)
def free_port():
    with socket.socket() as s:s.bind(("127.0.0.1",0));return s.getsockname()[1]
def cli(*args):
    env=dict(os.environ);env.pop("RATTLE_STUDIO_WORKSPACE_ROOT",None)
    r=subprocess.run(["dotnet",str(DLL),"--cli",*map(str,args)],env=env,capture_output=True,text=True,encoding="utf8",timeout=1980)
    try:body=json.loads(r.stdout)
    except ValueError:body=None
    if body is not None:assert body["exitCode"]==r.returncode
    return r.returncode,body,r.stdout
def status(result,code,name):return result[0]==code and result[1]["status"]==name
def digest(identity):return hashlib.sha256(json.dumps(identity,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure pinned Rattle engine")
with tempfile.TemporaryDirectory(prefix="rattle-cli-") as d:
    root=Path(d);workspace=root/"workspaces";workspace.mkdir();evidence=root/"verified.json";port=free_port()
    params=["--workspace","division","--language","javascript","--contract",CONTRACT,"--port",port]
    check("help without workspace or server",cli("help")[0]==0 and "--cli replay" in cli("help")[2])
    check("unknown option refused",status(cli("verify","--url","http://example.invalid"),2,"InvalidArguments"))
    check("duplicate argument refused",status(cli("inspect","--evidence","a","--evidence","b"),2,"InvalidArguments"))
    check("port range enforced",status(cli("verify","--workspace","division","--port",65536),2,"InvalidPort"))
    check("workspace traversal refused",status(cli("verify","--workspace","../other","--port",port),2,"InvalidWorkspace"))
    check("missing explicit contract refused",status(cli("verify","--workspace","division","--language","javascript","--port",port),2,"ContractAndLanguageRequired"))
    check("unavailable API never passes",status(cli("verify",*params),4,"VerificationUnavailable"))
    check("missing evidence invalid offline",status(cli("inspect","--evidence",evidence),5,"InvalidEvidence"))
    hits=[]
    class Redirect(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(302);self.send_header("Location",f"http://127.0.0.1:{self.server.server_port}/other");self.end_headers()
        def log_message(self,*args):pass
    with ThreadingHTTPServer(("127.0.0.1",0),Redirect) as fake:
        thread=threading.Thread(target=fake.serve_forever,daemon=True);thread.start()
        try:check("no HTTP redirects followed",status(cli("verify",*params[:-1],fake.server_port),4,"SessionUnavailable") and hits==["/api/session"])
        finally:fake.shutdown();thread.join()
    base=f"http://127.0.0.1:{port}";token=None
    opener=request.build_opener(request.ProxyHandler({}))
    def call(path,method="GET",body=None):
        h={"Content-Type":"application/json"}
        if token:h["X-Rattle-Session"]=token
        with opener.open(request.Request(base+path,data=json.dumps(body).encode() if body else None,method=method,headers=h),timeout=5) as r:
            return r.code,json.load(r)
    with tempfile.TemporaryFile() as log:
        proc=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(workspace)),stdout=log,stderr=subprocess.STDOUT)
        try:
            for i in range(150):
                try:
                    token=call("/api/session")[1]["token"];break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            check("real API creates reference fixtures",call("/api/editor/project","POST",{"name":"division","template":"division"})[0]==201 and call("/api/editor/project","POST",{"name":"addition","template":"conformance"})[0]==201)
            r=cli("verify",*params,"--out",evidence)
            check("fresh proof and runtime through CLI",status(r,0,"ReferenceProofAndRuntimeMatch") and evidence.exists())
            result=json.loads(evidence.read_text(encoding="utf8"))
            original=evidence.read_bytes()
            check("portable digest matches independently",result["evidenceId"]==digest(result["identity"])==r[1]["evidenceId"] and result["identity"]["checkedPairs"]==65536 and result["identity"]["mismatches"]==0)
            check("no workspace path, token or temporary proof fields",set(result)=={"schemaVersion","evidenceId","identity"} and token.encode() not in original and str(workspace).encode() not in original and b"target" not in original and b"logPath" not in original)
            check("offline integrity not claimed as proof",status(cli("inspect","--evidence",evidence),0,"IntegrityMatchedOnly"))
            check("existing output not overwritten",status(cli("verify",*params,"--out",evidence),5,"OutputNotAvailable") and evidence.read_bytes()==original)
            replay=["replay","--workspace","division","--evidence",evidence,"--port",port]
            check("fresh actual replay matches",status(cli(*replay),0,"Matched"))
            tampered=root/"tampered.json"
            result["identity"]["checkedPairs"]=1
            tampered.write_text(json.dumps(result),encoding="utf8")
            check("truncated domain rejected even with rebuilt ID",status(cli("inspect","--evidence",tampered),5,"InvalidEvidence"))
            result["evidenceId"]=digest(result["identity"]);tampered.write_text(json.dumps(result),encoding="utf8")
            check("self-consistent incomplete evidence rejected",status(cli("inspect","--evidence",tampered),5,"InvalidEvidence"))
            tampered.write_bytes(original.replace(b'"schemaVersion": 1',b'"schemaVersion": 1, "schemaVersion": 1',1))
            check("duplicate envelope key rejected",status(cli("inspect","--evidence",tampered),5,"InvalidEvidence"))
            tampered.write_bytes(b" "*65537)
            check("oversized evidence rejected",status(cli("inspect","--evidence",tampered),5,"InvalidEvidence"))
            source=workspace/"division/implementation.mjs";src=source.read_bytes()
            try:
                source.write_bytes(src+b"\n// Semantically unchanged, new exact source identity.\n")
                check("same behavior changed source cannot replay",status(cli(*replay),3,"Different"))
                source.write_bytes(src.replace(b"quotient * 256",b"0 * 256"))
                output=root/"failed.json";r=cli("verify",*params,"--out",output)
                check("actual mutant counterexample and no success artifact",status(r,3,"RuntimeMismatch") and r[1]["counterexample"]["base"]==1 and r[1]["counterexample"]["delta"]==1 and not output.exists())
            finally:source.write_bytes(src)
            check("wrong model is not established",status(cli("replay","--workspace","addition","--evidence",evidence,"--port",port),4,"ReferenceModelMismatch"))
            add_file=root/"addition.json"
            r=cli("verify","--workspace","addition","--language","javascript","--contract",ADD,"--port",port,"--out",add_file)
            check("legacy addition also verified",status(r,0,"ReferenceProofAndRuntimeMatch") and json.loads(add_file.read_text())["identity"]["contract"]==ADD)
            check("source identity restoration replays",status(cli(*replay),0,"Matched") and evidence.read_bytes()==original)
            print(f"CLI EVIDENCE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
