"""Real packaged Windows app (isolated install root, restricted PATH; not a clean OS VM)."""
import hashlib, json, os, shutil, socket, subprocess, tempfile, time, zipfile
from pathlib import Path
from urllib import request, error
from urllib.parse import quote
from smoke_tempdir import smoke_tempdir
import sys

ROOT=Path(__file__).resolve().parents[1]
if len(sys.argv) not in (2,3):raise SystemExit("usage: release_smoke.py <candidate.zip> [engine.tar.gz]")
archive=Path(sys.argv[1]).resolve()
pwsh=shutil.which("pwsh") or shutil.which("powershell")
if not pwsh:raise RuntimeError("PowerShell required")
passed=0
def check(name,condition):
    global passed
    if not condition:raise AssertionError(name)
    passed+=1
    print("PASS",name,flush=True)
def ps(script,*args):
    return subprocess.run([pwsh,"-NoProfile","-File",str(script),*map(str,args)],capture_output=True,text=True,encoding="utf8",errors="replace",timeout=120)
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def free_port():
    with socket.socket() as s:s.bind(("127.0.0.1",0));return s.getsockname()[1]
opener=request.build_opener(request.ProxyHandler({}))

checksum=Path(str(archive)+".sha256").read_text().split()[0]
check("ZIP SHA256 matches",sha(archive)==checksum)
with smoke_tempdir(prefix="rattle-release-") as d:
    root=Path(d);extracted=root/"extracted";extracted.mkdir()
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            resolved=(extracted/member.filename).resolve()
            if not resolved.is_relative_to(extracted.resolve()):raise AssertionError("zip traversal")
        z.extractall(extracted)
    manifest=json.loads((extracted/"manifest.json").read_text(encoding="utf8"))
    check("manifest runtime and engine boundary",manifest["commit"] and manifest["runtime"]=="10.0.16" and manifest["selfContained"] is True and manifest["engineBundled"] is False)
    if "engineArtifact" in manifest:
        engine=manifest["engineArtifact"]
        check("separate engine reference and guide included",engine["platform"]=="linux-x64" and engine["stage"]=="final" and engine["compilerSha256"]=="f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0" and (extracted/"ENGINE-README.md").is_file())
        if len(sys.argv)!=3:raise RuntimeError("verify referenced engine archive explicitly")
        engine_archive=Path(sys.argv[2]).resolve()
        check("exact engine archive digest matches package reference",engine_archive.name==engine["fileName"] and sha(engine_archive)==engine["sha256"])
    verify=extracted/"Verify-Package.ps1"
    r=ps(verify,"-PackageRoot",extracted)
    check("extracted package verifies all files",r.returncode==0)
    readme=extracted/"README.md";original=readme.read_bytes()
    readme.write_bytes(original+b"tamper")
    r=ps(verify,"-PackageRoot",extracted)
    check("tampered package rejected",r.returncode!=0)
    readme.write_bytes(original)
    extra=extracted/"unlisted.txt";extra.write_text("unexpected")
    r=ps(verify,"-PackageRoot",extracted)
    check("unlisted file rejected",r.returncode!=0)
    extra.unlink()
    install_root=root/"Bản thử Studio"
    r=ps(extracted/"Install.ps1","-InstallRoot",install_root)
    if r.returncode:print(r.stdout,r.stderr,flush=True)
    version=install_root/"versions"/manifest["version"]
    workspace=install_root/"workspaces"
    check("per-user style versioned install",r.returncode==0 and (version/"app/RattleStudio.Api.exe").is_file() and workspace.is_dir())
    check("installed package verifies",ps(version/"Verify-Package.ps1","-PackageRoot",version).returncode==0)
    sentinel=workspace/"keep.txt";sentinel.write_text("preserve")
    check("existing version refused, data preserved",ps(extracted/"Install.ps1","-InstallRoot",install_root).returncode!=0 and sentinel.read_text()=="preserve")

    system=Path(os.environ["WINDIR"])
    restricted=str(system/"System32")+os.pathsep+str(system)
    check("SDK absent from restricted PATH",shutil.which("dotnet",path=restricted) is None)
    cli_help=subprocess.run([str(version/"app/RattleStudio.Api.exe"),"--cli","help"],env=dict(os.environ,PATH=restricted,DOTNET_ROOT="",DOTNET_ROOT_X64=""),capture_output=True,text=True,encoding="utf8",timeout=10)
    check("packaged CLI help without SDK or server",cli_help.returncode==0 and "--cli replay" in cli_help.stdout)
    engine_keys=("RATTLE_STUDIO_RATTLE_ROOT","RATTLE_STUDIO_BAZEL_EXECUTABLE","RATTLE_STUDIO_RATTLE_SHA256",
                 "RATTLE_STUDIO_RATTLE_STAGE","RATTLE_STUDIO_RATTLE_BAZEL_CACHE","RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS",
                 "RATTLE_STUDIO_ANTT_EXECUTABLE","RATTLE_STUDIO_ANTT_WSL_DISTRO","RATTLE_STUDIO_ANTT_WSL_USER")
    env=dict(os.environ,PATH=restricted,DOTNET_ROOT="",DOTNET_ROOT_X64="")
    for key in engine_keys:env.pop(key,None)
    class Running:
        def __init__(self,runner_env=None):self.port=free_port();self.env=env if runner_env is None else runner_env
        def __enter__(self):
            self.token=None;self.log=tempfile.TemporaryFile()
            self.process=subprocess.Popen([pwsh,"-NoProfile","-File",str(version/"Start-Studio.ps1"),"-WorkspaceRoot",str(workspace),"-Port",str(self.port)],env=self.env,stdout=self.log,stderr=subprocess.STDOUT)
            try:
                for _ in range(160):
                    if self.process.poll() is not None:raise RuntimeError("launcher exited")
                    try:
                        code,value=self.call("/api/session",authorized=False)
                        if code==200:self.token=value["token"];return self
                    except OSError:pass
                    time.sleep(.1)
                raise RuntimeError("launcher not ready")
            except BaseException:
                self.log.seek(0);print(self.log.read().decode("utf8",errors="replace")[-3000:]);self.__exit__(None,None,None);raise
        def __exit__(self,*args):
            if self.process.poll() is None:
                # Only the exact process tree started by this test, never a live Studio preview.
                subprocess.run([str(system/"System32/taskkill.exe"),"/PID",str(self.process.pid),"/T","/F"],capture_output=True,timeout=15)
                self.process.wait(timeout=15)
            self.log.close()
        def call(self,path,method="GET",data=None,authorized=True,timeout=3):
            header={"Content-Type":"application/json"}
            if authorized and self.token:header["X-Rattle-Session"]=self.token
            req=request.Request(f"http://127.0.0.1:{self.port}"+path,data=None if data is None else json.dumps(data).encode(),headers=header,method=method)
            try:res=opener.open(req,timeout=timeout)
            except error.HTTPError as exc:res=exc
            with res:
                raw=res.read()
                return res.code,json.loads(raw) if raw and "json" in res.headers.get("Content-Type","") else raw
    with Running() as server:
        status,health=server.call("/api/health")
        check("installed launcher starts without SDK on PATH",status==200 and health["status"]=="ready")
        check("missing bundled engine not claimed",health["formalVerification"]=="unavailable")
        status,html=server.call("/")
        check("packaged frontend present",status==200 and b"Rattle Studio" in html)
        check("creates project in persistent root",server.call("/api/editor/project","POST",{"name":"demo"})[0]==201)
        status,saved=server.call("/api/editor/file","POST",{"workspace":"demo","path":"hello.txt","text":"Tiếng Việt","revision":None})
        check("installed editor actual disk bytes",status==201 and (workspace/"demo/hello.txt").read_text(encoding="utf8")=="Tiếng Việt" and saved["historyRecorded"])
        check("local session protected",server.call("/api/editor/files?workspace=demo",authorized=False)[0]==401)
        status,job=server.call("/api/jobs","POST",{"workspace":"demo","adapterId":"node-test"})
        if status!=202:raise AssertionError("job submission")
        for _ in range(100):
            _,result=server.call("/api/jobs/"+job["id"])
            if result["phase"]=="Finished":break
            time.sleep(.05)
        check("missing Node runtime honestly blocked",result["assessment"]["status"]=="Blocked")
        status,dotnet_job=server.call("/api/jobs","POST",{"workspace":"demo","adapterId":"dotnet-test"})
        if status!=202:raise AssertionError("dotnet job submission")
        for _ in range(100):
            _,dotnet_result=server.call("/api/jobs/"+dotnet_job["id"])
            if dotnet_result["phase"]=="Finished":break
            time.sleep(.05)
        check("missing SDK does not imply VSTest readiness",dotnet_result["assessment"]["status"]=="Blocked")
    with Running() as server:
        status,read=server.call("/api/editor/file?workspace=demo&path=hello.txt")
        check("launcher restart preserves file and revision",status==200 and read["text"]=="Tiếng Việt" and read["revision"]==saved["file"]["revision"])
        status,history=server.call("/api/editor/history?workspace=demo&path=hello.txt")
        check("launcher restart preserves revision history",status==200 and len(history)==1)
        status,restored=server.call("/api/jobs/"+job["id"])
        check("launcher restart restores recorded blocked job",status==200 and restored["assessment"]["status"]=="Blocked")
    # Real framework test with Vietnamese path, exact original diagnostics and no SDK.
    node=shutil.which("node")
    if not node:raise RuntimeError("Node runtime required for Unicode workspace smoke")
    node_env=dict(env,PATH=restricted+os.pathsep+str(Path(node).parent))
    with Running(node_env) as server:
        project="Dự án mẫu"
        check("Unicode project created under Unicode install root",server.call("/api/editor/project","POST",{"name":project})[0]==201 and (workspace/project).is_dir())
        out="Đã tải dữ liệu mẫu"
        err="Thiếu mục kiểm tra — 確認する"
        def run_unicode(expected):
            path="example.test.cjs"
            current=server.call("/api/editor/file?workspace="+quote(project)+"&path="+path)
            revision=current[1]["revision"] if current[0]==200 else None
            comparison="1" if expected=="Passed" else "2"
            source=("const {test}=require('node:test');const assert=require('node:assert/strict');"
                "test('unicode workspace path',()=>{assert.ok(process.cwd().includes("+json.dumps(project,ensure_ascii=False)+"));"
                "process.stdout.write("+json.dumps(out+"\n",ensure_ascii=False)+");"
                "process.stderr.write("+json.dumps(err+"\n",ensure_ascii=False)+");"
                "assert.equal(1,"+comparison+");});")
            status,_=server.call("/api/editor/file","POST" if revision is None else "PUT",{"workspace":project,"path":path,"text":source,"revision":revision})
            if status not in (200,201):raise AssertionError("save unicode fixture")
            assert (workspace/project/path).read_text(encoding="utf8")==source
            status,job=server.call("/api/jobs","POST",{"workspace":project,"adapterId":"node-test"})
            if status!=202:raise AssertionError("submit unicode fixture")
            for _ in range(200):
                _,result=server.call("/api/jobs/"+job["id"])
                if result["phase"]=="Finished":break
                time.sleep(.05)
            else:raise AssertionError("unicode fixture timeout")
            proc=result["process"]
            logs=proc["standardOutput"]+"\n"+proc["standardError"]
            check("real Unicode path Node "+expected,result["assessment"]["status"]==expected and result["assessment"]["total"]==1)
            if not (out in logs and err in logs and not "\ufffd" in logs):print("RAW LOG",repr(logs),flush=True)
            check("Unicode stdout/stderr sentinels preserved "+expected,out in logs and err in logs and not "\ufffd" in logs)
        run_unicode("Passed")
        run_unicode("Failed")
    # Explicit portable engine acceptance: same installed Windows app, no SDK, actual verified Linux/WSL engine.
    if os.environ.get("RATTLE_STUDIO_PACKAGE_ENGINE_SMOKE")=="1":
        if "engineArtifact" not in manifest:raise AssertionError("engine reference required")
        engine_env=dict(env)
        for key in engine_keys:
            if key in os.environ:engine_env[key]=os.environ[key]
        if engine_env.get("RATTLE_STUDIO_RATTLE_STAGE")!="final" or engine_env.get("RATTLE_STUDIO_RATTLE_SHA256")!=manifest["engineArtifact"]["compilerSha256"]:
            raise AssertionError("configure exact referenced final engine")
        shutil.copytree(ROOT/"tests/fixtures/rattle-lib-good",workspace/"rattle-good")
        shutil.copytree(ROOT/"tests/fixtures/rattle-lib-bad",workspace/"rattle-bad")
        shutil.copytree(ROOT/"tests/fixtures/antt-good",workspace/"antt-good")
        if engine_env.get("RATTLE_STUDIO_ANTT_WSL_DISTRO"):
            distro=engine_env["RATTLE_STUDIO_ANTT_WSL_DISTRO"]
            linux_user=engine_env["RATTLE_STUDIO_ANTT_WSL_USER"]
            identity=subprocess.run([str(system/"System32/wsl.exe"),"-d",distro,"-u",linux_user,"--exec","/usr/bin/id","-u"],capture_output=True,timeout=20)
            check("explicit configured WSL identity is non-root",identity.returncode==0 and identity.stdout.decode("utf8",errors="replace").strip().isdecimal() and int(identity.stdout.decode("utf8").strip())>0)
            print("WSL acceptance",distro,linux_user,engine_env["RATTLE_STUDIO_RATTLE_ROOT"],flush=True)
            bad_env=dict(engine_env,RATTLE_STUDIO_ANTT_WSL_DISTRO="RattleStudio-Missing-"+root.name)
            with Running(bad_env) as server:
                status,bad_probe=server.call("/api/rattle/engine",timeout=30)
                check("missing configured WSL distro does not fall back",status==200 and bad_probe["ready"] is False)
                status,bad_antt=server.call("/api/engine",timeout=30)
                check("AnTT missing distro also not ready",status==200 and bad_antt["anTTReady"] is False)
        with Running(engine_env) as server:
            status,probe=server.call("/api/rattle/engine",timeout=30)
            check("installed app probes exact referenced compiler under Unicode path",status==200 and probe["ready"] and probe["stage"]=="final" and probe["compilerSha"]==manifest["engineArtifact"]["compilerSha256"])
            status,antt=server.call("/api/engine",timeout=30)
            check("installed app probes actual AnTT",status==200 and antt["anTTReady"])
            status,antt=server.call("/api/proofs/check","POST",{"workspace":"antt-good","file":"Lib.antt"},timeout=180)
            check("installed app real AnTT proof",status==200 and antt["assessment"]["status"]=="AcceptedClean")
            limit=int(engine_env.get("RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS","1800"))+60
            status,good=server.call("/api/proofs/rattle","POST",{"workspace":"rattle-good"},timeout=limit)
            if status!=200 or good["status"]!="CheckedLibrary":print("RATTLE PACKAGE GOOD",json.dumps(good,ensure_ascii=False),flush=True)
            check("installed app whole library checked with theorem and typing",status==200 and good["status"]=="CheckedLibrary" and good["exitCode"]==0 and all(len(good.get(k) or "")==64 for k in ("sourceSha","theoremSha","typingSha")) and good["compilerSha"]==manifest["engineArtifact"]["compilerSha256"])
            status,bad=server.call("/api/proofs/rattle","POST",{"workspace":"rattle-bad"},timeout=limit)
            if status!=200 or bad["status"]!="Rejected":print("RATTLE PACKAGE BAD",json.dumps(bad,ensure_ascii=False),flush=True)
            check("installed app rejects actual counterexample",status==200 and bad["status"]=="Rejected" and bad["exitCode"]==1 and "The hypotheses hold, and the goal fails" in bad["detail"] and bad["sourceSha"]!=good["sourceSha"])
    # Contract acceptance: the exact installed app proves and exercises its embedded contract.
    if os.environ.get("RATTLE_STUDIO_PACKAGE_ENGINE_SMOKE")=="1":
        full_env=dict(engine_env,PATH=os.environ["PATH"],DOTNET_ROOT=os.environ["DOTNET_ROOT"])
        with Running(full_env) as server:
            expected_commit=os.environ.get("RATTLE_STUDIO_EXPECTED_COMMIT")
            if not expected_commit:raise AssertionError("Provide RATTLE_STUDIO_EXPECTED_COMMIT for full package acceptance")
            check("exact manifest commit",manifest["commit"]==expected_commit)
            check("installed embedded conformance template",server.call("/api/editor/project","POST",{"name":"contract-demo","template":"conformance"})[0]==201)
            payload={"workspace":"contract-demo","language":"javascript"}
            endpoint="/api/contracts/check"
            status,proof=server.call(endpoint,"POST",payload,timeout=1860)
            check("installed real model proof and JS runtime",status==200 and proof["status"]=="ReferenceProofAndRuntimeMatch" and proof["modelProof"]["status"]=="CheckedLibrary" and proof["runtimeTest"]["checkedPairs"]==65536 and proof["runtimeTest"]["mismatches"]==0 and len(proof["evidenceId"])==64)
            evidence=proof["evidenceId"]
            print("Package combined evidence ID",evidence,flush=True)
            expected_file=os.environ.get("RATTLE_STUDIO_EXPECTED_EVIDENCE_FILE")
            if not expected_file:raise AssertionError("Provide the fresh source contract evidence JSON from this release run")
            previous=json.loads(Path(expected_file).read_text(encoding="utf8"))
            source_result=next(item for item in previous if item.get("status")=="ReferenceProofAndRuntimeMatch" and item.get("replayStatus")=="NotRequested")
            check("packaged proof and runtime reproduce source evidence ID",source_result["evidenceId"]==evidence and source_result["runtimeTest"]["source"]==proof["runtimeTest"]["source"] and source_result["modelProof"]["sourceSha"]==proof["modelProof"]["sourceSha"])
            status,replay=server.call(endpoint,"POST",dict(payload,expectedEvidenceId=evidence),timeout=1860)
            check("installed fresh replay matches",status==200 and replay["replayStatus"]=="Matched" and replay["evidenceId"]==evidence and replay["modelProof"]["target"]!=proof["modelProof"]["target"])
            for lang in ("python","csharp"):
                status,result=server.call("/api/conformance/check","POST",dict(payload,language=lang),timeout=180)
                check("installed actual "+lang+" finite runtime",status==200 and result["status"]=="MatchedFiniteDomain" and result["checkedPairs"]==65536 and result["mismatches"]==0)
            source=workspace/"contract-demo/implementation.mjs"
            original=source.read_bytes()
            try:
                source.write_bytes(original.replace(b"result += 1;",b"result += 0;"))
                assert source.read_bytes()!=original
                status,bad=server.call(endpoint,"POST",dict(payload,expectedEvidenceId=evidence),timeout=1860)
                check("installed proof does not hide runtime counterexample",status==200 and bad["status"]=="RuntimeMismatch" and bad["evidenceId"] is None and bad["runtimeTest"]["counterexample"]["base"]==0 and bad["runtimeTest"]["counterexample"]["delta"]==1)
            finally:
                source.write_bytes(original)
            model=workspace/"contract-demo/proofs/Invariants.antt"
            original=model.read_bytes()
            try:
                model.write_bytes(original+b"\n")
                status,bad=server.call(endpoint,"POST",payload,timeout=1860)
                check("installed changed model refuses combined evidence",status==200 and bad["status"]=="ReferenceModelMismatch" and bad["evidenceId"] is None)
            finally:
                model.write_bytes(original)
            check("installed embedded Euclidean template",server.call("/api/editor/project","POST",{"name":"division-demo","template":"division"})[0]==201)
            division_payload={"workspace":"division-demo","language":"javascript","contract":"euclidean-divrem-u8-v1"}
            status,division=server.call(endpoint,"POST",division_payload,timeout=1860)
            check("installed Euclidean model and runtime",status==200 and division["status"]=="ReferenceProofAndRuntimeMatch" and division["contract"]=="euclidean-divrem-u8-v1" and division["runtimeTest"]["checkedPairs"]==65536 and division["runtimeTest"]["mismatches"]==0)
            division_file=os.environ.get("RATTLE_STUDIO_EXPECTED_EUCLIDEAN_FILE")
            if not division_file:raise AssertionError("Provide fresh Euclidean source evidence")
            source_division=next(item for item in json.loads(Path(division_file).read_text(encoding="utf8")) if item.get("status")=="ReferenceProofAndRuntimeMatch" and item.get("language")=="javascript" and item.get("replayStatus")=="NotRequested")
            division_id=division["evidenceId"]
            print("Package Euclidean evidence ID",division_id,flush=True)
            check("packaged Euclidean evidence matches source",division_id==source_division["evidenceId"] and division["modelProof"]["sourceSha"]==source_division["modelProof"]["sourceSha"] and division["runtimeTest"]["source"]==source_division["runtimeTest"]["source"])
            status,replay_division=server.call(endpoint,"POST",dict(division_payload,expectedEvidenceId=division_id),timeout=1860)
            check("installed fresh Euclidean replay matches",status==200 and replay_division["replayStatus"]=="Matched" and replay_division["evidenceId"]==division_id and replay_division["modelProof"]["target"]!=division["modelProof"]["target"])
            cli_evidence=root/"cli-euclidean.json"
            def installed_cli(*args):
                result=subprocess.run([str(version/"app/RattleStudio.Api.exe"),"--cli",*map(str,args)],env=env,capture_output=True,text=True,encoding="utf8",timeout=1980)
                body=json.loads(result.stdout)
                return result.returncode,body
            code,result=installed_cli("verify","--workspace","division-demo","--language","javascript","--contract","euclidean-divrem-u8-v1","--port",server.port,"--out",cli_evidence)
            check("packaged CLI fresh proof and runtime without SDK in client PATH",code==0 and result["status"]=="ReferenceProofAndRuntimeMatch" and result["evidenceId"]==division_id and cli_evidence.is_file())
            code,result=installed_cli("inspect","--evidence",cli_evidence)
            check("packaged CLI offline integrity only",code==0 and result["status"]=="IntegrityMatchedOnly")
            code,result=installed_cli("replay","--workspace","division-demo","--evidence",cli_evidence,"--port",server.port)
            check("packaged CLI fresh replay reproduces source ID",code==0 and result["status"]=="Matched" and result["evidenceId"]==division_id)
            bad_file=root/"invalid-cli-evidence.json"
            bad_file.write_bytes(cli_evidence.read_bytes().replace(division_id.encode(),b"0"*64))
            code,result=installed_cli("inspect","--evidence",bad_file)
            check("packaged CLI rejects tampered envelope",code==5 and result["status"]=="InvalidEvidence")
            source=workspace/"division-demo/implementation.mjs"
            original=source.read_bytes()
            try:
                source.write_bytes(original.replace(b"quotient * 256",b"0 * 256"))
                code,result=installed_cli("replay","--workspace","division-demo","--evidence",cli_evidence,"--port",server.port)
                check("packaged CLI mismatch exits nonzero",code==3 and result["status"]=="RuntimeMismatch" and result["counterexample"]["base"]==1 and result["counterexample"]["delta"]==1)
            finally:source.write_bytes(original)
            check("installed embedded interval template",server.call("/api/editor/project","POST",{"name":"interval-demo","template":"interval"})[0]==201)
            interval_payload={"workspace":"interval-demo","language":"javascript","contract":"interval-overlap-nibble-v1"}
            status,interval=server.call(endpoint,"POST",interval_payload,timeout=1860)
            check("installed interval model and runtime",status==200 and interval["status"]=="ReferenceProofAndRuntimeMatch" and interval["contract"]=="interval-overlap-nibble-v1" and interval["runtimeTest"]["checkedPairs"]==65536 and interval["runtimeTest"]["mismatches"]==0)
            interval_file=os.environ.get("RATTLE_STUDIO_EXPECTED_INTERVAL_FILE")
            if not interval_file:raise AssertionError("Provide fresh interval source evidence")
            source_interval=next(item for item in json.loads(Path(interval_file).read_text(encoding="utf8")) if item.get("status")=="ReferenceProofAndRuntimeMatch" and item.get("language")=="javascript" and item.get("replayStatus")=="NotRequested")
            interval_id=interval["evidenceId"]
            print("Package interval evidence ID",interval_id,flush=True)
            check("packaged interval evidence matches source",interval_id==source_interval["evidenceId"] and interval["modelProof"]["sourceSha"]==source_interval["modelProof"]["sourceSha"] and interval["runtimeTest"]["source"]==source_interval["runtimeTest"]["source"])
            status,replay_interval=server.call(endpoint,"POST",dict(interval_payload,expectedEvidenceId=interval_id),timeout=1860)
            check("installed fresh interval replay matches",status==200 and replay_interval["replayStatus"]=="Matched" and replay_interval["evidenceId"]==interval_id and replay_interval["modelProof"]["target"]!=interval["modelProof"]["target"])
            interval_cli=root/"cli-interval.json"
            code,result=installed_cli("verify","--workspace","interval-demo","--language","javascript","--contract","interval-overlap-nibble-v1","--port",server.port,"--out",interval_cli)
            check("packaged CLI verifies interval contract",code==0 and result["status"]=="ReferenceProofAndRuntimeMatch" and result["evidenceId"]==interval_id and interval_cli.is_file())
            code,result=installed_cli("replay","--workspace","interval-demo","--evidence",interval_cli,"--port",server.port)
            check("packaged CLI interval replay matches",code==0 and result["status"]=="Matched" and result["evidenceId"]==interval_id)
            status,multi=server.call("/api/contracts/batch","POST",{"workspace":"interval-demo","contract":"interval-overlap-nibble-v1"},timeout=2040)
            check("installed one fresh proof and three complete finite runtimes",status==200 and multi["status"]=="ReferenceProofAndRuntimeMatch" and multi["proofInvocations"]==1 and multi["modelProof"]["status"]=="CheckedLibrary" and [row["language"] for row in multi["runs"]]==["javascript","python","csharp"] and all(row["runtimeTest"]["checkedPairs"]==65536 and row["runtimeTest"]["mismatches"]==0 for row in multi["runs"]))
            expected_ids={r["language"]:r["evidenceId"] for r in json.loads(Path(interval_file).read_text(encoding="utf8")) if r.get("status")=="ReferenceProofAndRuntimeMatch" and r.get("replayStatus")=="NotRequested"}
            check("installed batch all three IDs match independent source evidence",len(expected_ids)==3 and {row["language"]:row["evidenceId"] for row in multi["runs"]}==expected_ids)
            check("installed batch fresh target and exact runtime snapshots",multi["modelProof"]["target"] not in (interval["modelProof"]["target"],replay_interval["modelProof"]["target"]) and all(row["before"]==row["after"] and row["before"]["implementation"]==row["runtimeTest"]["source"] and row["before"]["modelSourceSha"]==multi["modelProof"]["sourceSha"] for row in multi["runs"]))
            batch_cli=root/"cli-batch.json"
            code,result=installed_cli("batch","--workspace","interval-demo","--contract","interval-overlap-nibble-v1","--port",server.port,"--out",batch_cli)
            check("packaged batch CLI verifies all three source identities",code==0 and result["evidenceIds"]==expected_ids and batch_cli.is_file())
            batch_id=result["batchId"]
            code,result=installed_cli("batch-inspect","--evidence",batch_cli)
            check("packaged batch CLI offline integrity matches",code==0 and result["status"]=="IntegrityMatchedOnly" and result["batchId"]==batch_id)
            code,result=installed_cli("batch-replay","--workspace","interval-demo","--evidence",batch_cli,"--port",server.port)
            check("packaged batch CLI replay matches",code==0 and result["status"]=="Matched" and result["batchId"]==batch_id and result["evidenceIds"]==expected_ids)
            check("installed allocation workspace",server.call("/api/editor/project","POST",{"name":"allocation-demo","template":"allocation"})[0]==201)
            allocation_file=os.environ.get("RATTLE_STUDIO_EXPECTED_ALLOCATION_FILE")
            if not allocation_file:raise AssertionError("Provide fresh allocation source evidence")
            allocation_ids={r["language"]:r["evidenceId"] for r in json.loads(Path(allocation_file).read_text(encoding="utf8")) if r.get("status")=="ReferenceProofAndRuntimeMatch" and r.get("replayStatus")=="NotRequested"}
            status,allocation=server.call("/api/contracts/batch","POST",{"workspace":"allocation-demo","contract":"priority-allocation-u8-v1"},timeout=2040)
            check("installed allocation proof and three exact source IDs",status==200 and allocation["status"]=="ReferenceProofAndRuntimeMatch" and allocation["proofInvocations"]==1 and len(allocation_ids)==3 and {row["language"]:row["evidenceId"] for row in allocation["runs"]}==allocation_ids and all(row["runtimeTest"]["checkedPairs"]==65536 and row["runtimeTest"]["mismatches"]==0 and row["before"]==row["after"] for row in allocation["runs"]))
            allocation_cli=root/"allocation-batch.json"
            code,result=installed_cli("batch","--workspace","allocation-demo","--contract","priority-allocation-u8-v1","--port",server.port,"--out",allocation_cli)
            check("installed allocation CLI verifies all three IDs",code==0 and result["evidenceIds"]==allocation_ids and allocation_cli.is_file())
            allocation_batch_id=result["batchId"]
            code,result=installed_cli("batch-replay","--workspace","allocation-demo","--evidence",allocation_cli,"--port",server.port)
            check("installed allocation CLI replays same batch ID",code==0 and result["status"]=="Matched" and result["batchId"]==allocation_batch_id and result["evidenceIds"]==allocation_ids)
            check("installed API and CLI allocation envelopes exactly match",allocation["portableEvidence"]==json.loads(allocation_cli.read_text(encoding="utf8")))
            status,inspected=server.call("/api/contracts/portable-inspect","POST",interval["portableEvidence"])
            check("installed single portable inspection is integrity only",status==200 and inspected["status"]=="IntegrityMatchedOnly" and inspected["evidenceId"]==interval_id)
            status,inspected=server.call("/api/contracts/portable-inspect","POST",allocation["portableEvidence"])
            check("installed batch portable inspection matches CLI evidence",status==200 and inspected["status"]=="IntegrityMatchedOnly" and inspected["batchId"]==allocation_batch_id and inspected["evidenceIds"]==allocation_ids)
            campaign_path=root/"campaign-manifest.json";campaign_report=root/"campaign-report.json"
            campaign_path.write_text(json.dumps({"schemaVersion":1,"entries":[{"workspace":"interval-demo","contract":"interval-overlap-nibble-v1","expectedBatchId":batch_id},{"workspace":"allocation-demo","contract":"priority-allocation-u8-v1","expectedBatchId":allocation_batch_id}]}),encoding="utf8")
            code,result=installed_cli("campaign","--manifest",campaign_path,"--port",server.port,"--out",campaign_report)
            check("packaged campaign fresh replay matches both contracts",code==0 and result["status"]=="AllMatched" and result["passed"]==2 and [row["status"] for row in result["entries"]]==["Matched","Matched"] and json.loads(campaign_report.read_text(encoding="utf8"))==result)
            check("packaged campaign exact batch identities",result["entries"][0]["evidence"]==json.loads(batch_cli.read_text(encoding="utf8")) and result["entries"][1]["evidence"]==json.loads(allocation_cli.read_text(encoding="utf8")))
print(f"PACKAGE SMOKE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
