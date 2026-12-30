"""Actual HTTP integration fixture. Standard library only; starts a dedicated loopback API."""
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
passes = []

def check(name, condition):
    if not condition:
        raise AssertionError(name)
    passes.append(name)
    print("PASS", name, flush=True)

with tempfile.TemporaryDirectory(prefix="rattle-api-test-") as temporary:
    base = Path(temporary)
    for name, code in {
        "positive": "const {test}=require('node:test');const a=require('node:assert/strict');test('ok',()=>a.equal(5,5));",
        "negative": "const {test}=require('node:test');const a=require('node:assert/strict');test('bad',()=>a.equal(5,6));",
        "slow": "const {test}=require('node:test');test('slow',async()=>{await new Promise(r=>setTimeout(r,60000));});",
    }.items():
        path = base / name
        path.mkdir()
        (path / "fixture.test.cjs").write_text(code, encoding="utf-8")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    env = dict(os.environ, RATTLE_STUDIO_PORT=str(port), RATTLE_STUDIO_WORKSPACE_ROOT=str(base))
    logfile = base / "server.log"
    with logfile.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(["dotnet", str(API)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        token = None
        def call(path, method="GET", data=None, authorized=True, extra=None):
            headers = dict(extra or {})
            if authorized and token:
                headers["X-Rattle-Session"] = token
            if data is not None:
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(origin+path, data=None if data is None else json.dumps(data).encode(), method=method, headers=headers)
            try:
                response = opener.open(req, timeout=3)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw = response.read()
                value = json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None
                return response.code, value, response.headers
        def await_job(job_id, phase="Finished"):
            deadline = time.monotonic()+20
            while time.monotonic()<deadline:
                status, job, _ = call(f"/api/jobs/{job_id}")
                if status == 200 and job["phase"] == phase:
                    return job
                time.sleep(.05)
            raise AssertionError(f"job did not reach {phase}")
        try:
            for _ in range(100):
                try:
                    status, health, _ = call("/api/health", authorized=False)
                    if status == 200: break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError("API did not become ready")
            check("health and formal engine unavailable honestly", health["status"] == "ready" and health["formalVerification"] == "unavailable")
            status, session, headers = call("/api/session", authorized=False)
            check("local session generated, no-store", status==200 and len(session["token"])==64 and "no-store" in headers["Cache-Control"])
            token = session["token"]
            check("unauthorized adapters rejected",call("/api/adapters",authorized=False)[0]==401)
            check("foreign browser origin rejected",call("/api/session",authorized=False,extra={"Origin":"https://untrusted.invalid"})[0]==403)
            check("foreign host rejected",call("/api/health",authorized=False,extra={"Host":f"untrusted.invalid:{port}"})[0]==403)
            status, adapters, _=call("/api/adapters")
            check("registered adapters listed",status==200 and {a["id"] for a in adapters}=={"node-test","dotnet-test","python-unittest","cypress-e2e","vitest","maven-test"})
            status,names,_=call("/api/workspaces")
            check("only workspace directories listed",status==200 and set(names)=={"positive","negative","slow"})
            check("path traversal rejected",call("/api/jobs","POST",{"workspace":"../","adapterId":"node-test"})[0]==400)
            check("unknown adapter rejected",call("/api/jobs","POST",{"workspace":"positive","adapterId":"exec"})[0]==400)
            check("unauthorized submission rejected",call("/api/jobs","POST",{"workspace":"positive","adapterId":"node-test"},authorized=False)[0]==401)
            status,job,_=call("/api/jobs","POST",{"workspace":"positive","adapterId":"node-test"})
            check("job accepted",status==202 and job["phase"]=="Queued")
            good=await_job(job["id"])
            check("real Node test passed via HTTP",good["assessment"]["status"]=="Passed" and good["assessment"]["total"]==1 and good["process"]["exitCode"]==0)
            status,job,_=call("/api/jobs","POST",{"workspace":"negative","adapterId":"node-test"})
            bad=await_job(job["id"])
            check("real Node test failed via HTTP",status==202 and bad["assessment"]["status"]=="Failed" and bad["process"]["exitCode"]!=0)
            check("unknown job returns 404",call(f"/api/jobs/{uuid.uuid4()}")[0]==404)
            status,job,_=call("/api/jobs","POST",{"workspace":"slow","adapterId":"node-test"})
            await_job(job["id"],"Running")
            cancel_status,_,_=call(f"/api/jobs/{job['id']}/cancel","POST",{})
            canceled=await_job(job["id"])
            check("running job cancellation through HTTP",status==202 and cancel_status==202 and canceled["assessment"]["status"]=="Cancelled")
            check("completed job cancellation rejected",call(f"/api/jobs/{job['id']}/cancel","POST",{})[0]==409)
            check("history retains jobs",len(call("/api/jobs")[1])==3)
            print(f"API INTEGRATION TOTAL {len(passes)} PASS {len(passes)} FAIL 0",flush=True)
        finally:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
