"""Actual Cypress and Vitest adapter integration through protected HTTP jobs."""
import json, os, shutil, socket, subprocess, tempfile, time
from pathlib import Path
from urllib import request, error

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"tests/fixtures/framework-js"
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
passed=0
results=[]
def check(name,condition):
    global passed
    if not condition: raise AssertionError(name)
    passed+=1
    print("PASS",name,flush=True)
def write(root, name, files):
    project=root/name
    project.mkdir()
    for rel,text in files.items():
        target=project/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(text,encoding="utf8")
    return project

VCONFIG="export default {test:{include:['*.test.js'],environment:'jsdom',maxWorkers:1}};"
VUE="""import {test,expect} from 'vitest';
import {mount} from '@vue/test-utils';
import {defineComponent,h} from 'vue';
const Card=defineComponent({render(){return h('p','Chào Việt Nam')}});
test('component shows Vietnamese text',()=>expect(mount(Card).text()).toBe('Chào Việt Nam'));
"""
CCONFIG="module.exports={e2e:{supportFile:false,specPattern:'e2e/**/*.cy.js'},video:false,screenshotOnRunFailure:false};"
with tempfile.TemporaryDirectory(prefix=".smoke-",dir=FIXTURE) as d:
    root=Path(d)
    write(root,"vitest-positive",{"vitest.config.mjs":VCONFIG,"sample.test.js":VUE})
    write(root,"vitest-negative",{"vitest.config.mjs":VCONFIG,"sample.test.js":VUE.replace(".toBe('Chào Việt Nam')",".toBe('Sai')")})
    write(root,"vitest-skipped",{"vitest.config.mjs":VCONFIG,"sample.test.js":VUE+"\ntest.skip('not run',()=>{});"})
    write(root,"vitest-empty",{"vitest.config.mjs":VCONFIG})
    write(root,"vitest-startup",{"vitest.config.mjs":"throw new Error('intentional startup failure');","old-report.json":json.dumps({"numTotalTests":1,"numPassedTests":1,"numFailedTests":0,"numPendingTests":0})})
    write(root,"cypress-positive",{"cypress.config.cjs":CCONFIG,"e2e/sample.cy.js":"describe('local',()=>{it('passes',()=>cy.wrap(2).should('eq',2));});"})
    write(root,"cypress-negative",{"cypress.config.cjs":CCONFIG,"e2e/sample.cy.js":"describe('local',()=>{it('fails',()=>cy.wrap(2).should('eq',3));});"})
    write(root,"cypress-skipped",{"cypress.config.cjs":CCONFIG,"e2e/sample.cy.js":"describe('local',()=>{it('passes',()=>cy.wrap(2).should('eq',2));it.skip('not run',()=>{});});"})
    write(root,"cypress-empty",{"cypress.config.cjs":CCONFIG})
    write(root,"cypress-startup",{"cypress.config.cjs":"throw new Error('intentional startup failure');","e2e/sample.cy.js":"it('never runs',()=>{});"})
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token=None
    def call(endpoint,method="GET",data=None):
        headers={"Content-Type":"application/json"}
        if token:headers["X-Rattle-Session"]=token
        req=request.Request(base+endpoint,data=None if data is None else json.dumps(data).encode(),headers=headers,method=method)
        try:response=opener.open(req,timeout=5)
        except error.HTTPError as exc:response=exc
        with response:
            raw=response.read()
            return response.code,json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root)),stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    code,session=call("/api/session")
                    if code==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            def run(project,adapter,expected,total=None):
                code,job=call("/api/jobs","POST",{"workspace":project,"adapterId":adapter})
                if code!=202:raise AssertionError((project,code,job))
                for _ in range(1300):
                    code,result=call("/api/jobs/"+job["id"])
                    if code==200 and result["phase"]=="Finished":break
                    time.sleep(.1)
                else:raise AssertionError("job timed out in harness")
                summary=result["assessment"]
                process=result.get("process") or {}
                print(project,json.dumps(summary),f"exit={process.get('exitCode')}",flush=True)
                evidence=[s for s in process.get("standardOutput","").splitlines() if s.startswith("RATTLE_FRAMEWORK_RESULT ")]
                print("\n".join(evidence),flush=True)
                results.append(result)
                if summary["status"]!=expected or (total is not None and summary["total"]!=total):
                    print(process.get("standardOutput","")[-4000:],process.get("standardError","")[-4000:],flush=True)
                check(project+" "+expected,summary["status"]==expected and (total is None or summary["total"]==total))
                return evidence
            positive=run("vitest-positive","vitest","Passed",1)
            prior=json.loads(positive[0].split(" ",1)[1])
            prior_path=Path(prior["report"])
            assert prior_path.is_file()
            stale=root/"vitest-startup"/".vitest/json/output.json"
            stale.parent.mkdir(parents=True)
            shutil.copy2(prior_path,stale)
            run("vitest-negative","vitest","Failed",1)
            run("vitest-skipped","vitest","Incomplete",2)
            run("vitest-empty","vitest","NoEvidence",0)
            blocked=run("vitest-startup","vitest","Blocked")
            fresh=json.loads(blocked[0].split(" ",1)[1])
            check("real prior green report not reused",stale.is_file() and fresh["report"]!=prior["report"] and not Path(fresh["report"]).exists())
            run("cypress-positive","cypress-e2e","Passed",1)
            run("cypress-negative","cypress-e2e","Failed",1)
            run("cypress-skipped","cypress-e2e","Incomplete",2)
            run("cypress-empty","cypress-e2e","NoEvidence",0)
            run("cypress-startup","cypress-e2e","Blocked")
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/framework-smoke-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
print(f"FRAMEWORK HTTP TOTAL {passed} PASS {passed} FAIL 0",flush=True)
