"""Actual local Maven/JUnit adapter through the Studio API; isolated workspace and repository settings."""
import json, os, shutil, socket, subprocess, tempfile, time
from pathlib import Path
from urllib import request, error

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"tests/fixtures/framework-java"
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
if not os.getenv("RATTLE_STUDIO_MAVEN_HOME") or not os.getenv("RATTLE_STUDIO_MAVEN_REPOSITORY"):
    raise RuntimeError("Configure isolated Maven home and repository for this test")
passed=0
results=[]
source=(FIXTURE/"src/test/java/SampleTest.java").read_text(encoding="utf8")
pom=(FIXTURE/"pom.xml").read_text(encoding="utf8")
with tempfile.TemporaryDirectory(prefix="rattle-java-smoke-") as d:
    root=Path(d)
    def make(name,code,config=pom):
        project=root/name
        project.mkdir()
        (project/"pom.xml").write_text(config,encoding="utf8")
        if code is not None:
            file=project/"src/test/java/SampleTest.java"
            file.parent.mkdir(parents=True)
            file.write_text(code,encoding="utf8")
        return project
    good=make("java-positive",source)
    make("java-negative",source.replace("assertEquals(4, 2+2)","assertEquals(5, 2+2)"))
    make("java-skipped",source.replace("@Test void","@org.junit.jupiter.api.Disabled @Test void"))
    make("java-empty",None)
    broken=make("java-startup",source,"<project>invalid")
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
    settings=str(FIXTURE/"settings.xml")
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root),RATTLE_STUDIO_MAVEN_SETTINGS=settings),stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    code,session=call("/api/session")
                    if code==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            def run(project,expected,total=None):
                global passed
                code,job=call("/api/jobs","POST",{"workspace":project,"adapterId":"maven-test"})
                if code!=202:raise AssertionError((project,code,job))
                for _ in range(1300):
                    code,result=call("/api/jobs/"+job["id"])
                    if code==200 and result["phase"]=="Finished":break
                    time.sleep(.1)
                else:raise AssertionError("job timed out in harness")
                summary=result["assessment"]
                process=result.get("process") or {}
                print(project,json.dumps(summary),f"exit={process.get('exitCode')}",flush=True)
                results.append(result)
                if summary["status"]!=expected or (total is not None and summary["total"]!=total):
                    print(process.get("standardOutput","")[-5000:],process.get("standardError","")[-5000:],flush=True)
                    raise AssertionError((project,expected,summary))
                passed+=1
                print("PASS",project,expected,flush=True)
            run("java-positive","Passed",1)
            reports=list((good/"target/surefire-reports").glob("TEST-*-rattle-*.xml"))
            if len(reports)!=1:raise AssertionError("per-run report suffix not found")
            dst=broken/"target/surefire-reports"
            dst.mkdir(parents=True)
            shutil.copy2(reports[0],dst/reports[0].name)
            run("java-negative","Failed",1)
            run("java-skipped","Incomplete",1)
            run("java-empty","NoEvidence",0)
            run("java-startup","Blocked")
            check=5
            assert passed==check
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/maven-smoke-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
print(f"MAVEN HTTP TOTAL {passed} PASS {passed} FAIL 0",flush=True)
