"""Real packaged Windows app (isolated install root, restricted PATH; not a clean OS VM)."""
import hashlib, json, os, shutil, socket, subprocess, tempfile, time, zipfile
from pathlib import Path
from urllib import request, error
import sys

ROOT=Path(__file__).resolve().parents[1]
if len(sys.argv)!=2:raise SystemExit("usage: release_smoke.py <candidate.zip>")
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
with tempfile.TemporaryDirectory(prefix="rattle-release-") as d:
    root=Path(d);extracted=root/"extracted";extracted.mkdir()
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            resolved=(extracted/member.filename).resolve()
            if not resolved.is_relative_to(extracted.resolve()):raise AssertionError("zip traversal")
        z.extractall(extracted)
    manifest=json.loads((extracted/"manifest.json").read_text(encoding="utf8"))
    check("manifest runtime and engine boundary",manifest["commit"] and manifest["runtime"]=="10.0.16" and manifest["selfContained"] is True and manifest["engineBundled"] is False)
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
    install_root=root/"install"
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
    env=dict(os.environ,PATH=restricted,DOTNET_ROOT="",DOTNET_ROOT_X64="",RATTLE_STUDIO_ANTT_EXECUTABLE="",RATTLE_STUDIO_ANTT_WSL_DISTRO="",RATTLE_STUDIO_ANTT_WSL_USER="")
    class Running:
        def __init__(self):self.port=free_port()
        def __enter__(self):
            self.token=None;self.log=tempfile.TemporaryFile()
            self.process=subprocess.Popen([pwsh,"-NoProfile","-File",str(version/"Start-Studio.ps1"),"-WorkspaceRoot",str(workspace),"-Port",str(self.port)],env=env,stdout=self.log,stderr=subprocess.STDOUT)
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
        def call(self,path,method="GET",data=None,authorized=True):
            header={"Content-Type":"application/json"}
            if authorized and self.token:header["X-Rattle-Session"]=self.token
            req=request.Request(f"http://127.0.0.1:{self.port}"+path,data=None if data is None else json.dumps(data).encode(),headers=header,method=method)
            try:res=opener.open(req,timeout=3)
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
print(f"PACKAGE SMOKE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
