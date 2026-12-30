"""Real Cypress package present / binary absent smoke. No install or change to a user's cache."""
import json, os, socket, subprocess, tempfile, time
from pathlib import Path
from urllib import request
ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
modules=Path(os.environ.get("RATTLE_STUDIO_FRAMEWORK_FIXTURE_NODE_MODULES",
    str(ROOT/"tests/fixtures/framework-js/node_modules"))).resolve(strict=True)
pkg=json.loads((modules/"cypress/package.json").read_text(encoding="utf8"))
assert pkg["version"]=="15.8.1", "use the verified fixture version"
with tempfile.TemporaryDirectory(prefix="rattle-readiness-") as d:
    root=Path(d)
    workspace=root/"workspace"
    fixture=workspace/"cypress-no-binary"
    (fixture/"e2e").mkdir(parents=True)
    (fixture/"cypress.config.cjs").write_text("module.exports={e2e:{supportFile:false,specPattern:'e2e/**/*.cy.js'},video:false};",encoding="utf8")
    (fixture/"e2e/sample.cy.js").write_text("it('should never run without binary',()=>cy.wrap(1).should('eq',1));",encoding="utf8")
    cache=root/"empty-cypress-cache"
    cache.mkdir()
    env=dict(os.environ,NODE_PATH=str(modules),CYPRESS_CACHE_FOLDER=str(cache),CYPRESS_INSTALL_BINARY="0")
    env.pop("CYPRESS_RUN_BINARY",None)
    resolved=subprocess.run(["node","-p","require('cypress/package.json').version"],cwd=fixture,env=env,capture_output=True,text=True,timeout=10)
    assert resolved.returncode==0 and resolved.stdout.strip()==pkg["version"], resolved.stderr
    print("PASS Cypress package available, isolated binary cache empty",flush=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    env.update(RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(workspace))
    opener=request.build_opener(request.ProxyHandler({}))
    token=None
    def call(path,data=None):
        headers={"Content-Type":"application/json"}
        if token:headers["X-Rattle-Session"]=token
        req=request.Request(f"http://127.0.0.1:{port}"+path,data=None if data is None else json.dumps(data).encode(),headers=headers)
        with opener.open(req,timeout=5) as response:return response.code,json.load(response)
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                try:
                    status,session=call("/api/session")
                    if status==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API not ready")
            status,job=call("/api/jobs",{"workspace":fixture.name,"adapterId":"cypress-e2e"})
            assert status==202
            for _ in range(300):
                _,result=call("/api/jobs/"+job["id"])
                if result["phase"]=="Finished":break
                time.sleep(.1)
            else:raise RuntimeError("job not finished")
            proc=result.get("process") or {}
            output=proc.get("standardOutput","")+"\n"+proc.get("standardError","")
            print(output[-3500:],flush=True)
            assert result["assessment"]["status"]=="Blocked",result["assessment"]
            assert result["assessment"]["total"] is None and result["assessment"]["failed"] is None,result["assessment"]
            assert "Cypress executable not found" in output and "empty-cypress-cache" in output and "15.8.1" in output,output
            print("PASS missing Cypress binary classified Blocked, not assertion failure",flush=True)
            print("ADAPTER READINESS TOTAL 2 PASS 2 FAIL 0",flush=True)
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
