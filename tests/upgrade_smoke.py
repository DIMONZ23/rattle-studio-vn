"""Real side-by-side upgrade from the old ZIP to a newer ZIP, disposable data only."""
import hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from urllib import request,error
from urllib.parse import quote
from smoke_tempdir import smoke_tempdir

if len(sys.argv)!=3:raise SystemExit("usage: upgrade_smoke.py <old.zip> <new.zip>")
old,new=map(lambda s:Path(s).resolve(strict=True),sys.argv[1:])
pwsh=shutil.which("pwsh") or shutil.which("powershell")
node=shutil.which("node")
if not pwsh or not node:raise RuntimeError("PowerShell and Node required")
system=Path(os.environ["WINDIR"])
env=dict(os.environ,PATH=os.pathsep.join(map(str,[system/"System32",system,Path(node).parent])),DOTNET_ROOT="",DOTNET_ROOT_X64="")
for k in list(env):
    if k.startswith("RATTLE_STUDIO_ANTT_") or k.startswith("RATTLE_STUDIO_RATTLE_"):env.pop(k)
opener=request.build_opener(request.ProxyHandler({}))
passed=0
def check(name,ok):
    global passed
    assert ok,name
    passed+=1;print("PASS",name,flush=True)
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def tree(root):
    return {p.relative_to(root).as_posix():sha(p) for p in root.rglob("*") if p.is_file()}
def unpack(archive,dest):
    assert sha(archive)==Path(str(archive)+".sha256").read_text().split()[0]
    dest.mkdir()
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            assert (dest/member.filename).resolve().is_relative_to(dest.resolve())
        z.extractall(dest)
    return json.loads((dest/"manifest.json").read_text(encoding="utf8"))
def install(unpacked,root):
    result=subprocess.run([pwsh,"-NoProfile","-File",str(unpacked/"Install.ps1"),"-InstallRoot",str(root)],capture_output=True,text=True,encoding="utf8",errors="replace",timeout=120)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
class Server:
    def __init__(self,version,workspace):
        self.version=version;self.workspace=workspace
        with socket.socket() as s:s.bind(("127.0.0.1",0));self.port=s.getsockname()[1]
        self.token=None
    def __enter__(self):
        self.log=tempfile.TemporaryFile()
        self.proc=subprocess.Popen([pwsh,"-NoProfile","-File",str(self.version/"Start-Studio.ps1"),"-WorkspaceRoot",str(self.workspace),"-Port",str(self.port)],env=env,stdout=self.log,stderr=subprocess.STDOUT)
        try:
            for _ in range(200):
                if self.proc.poll() is not None:raise RuntimeError("launcher exited")
                try:
                    code,r=self.call("/api/session")
                    if code==200:self.token=r["token"];return self
                except OSError:pass
                time.sleep(.1)
            raise RuntimeError("launcher did not start")
        except BaseException:
            self.log.seek(0);print(self.log.read().decode("utf8",errors="replace")[-3000:]);self.__exit__(None,None,None);raise
    def __exit__(self,*a):
        if self.proc.poll() is None:
            subprocess.run([str(system/"System32/taskkill.exe"),"/PID",str(self.proc.pid),"/T","/F"],capture_output=True,timeout=15)
            self.proc.wait(timeout=15)
        self.log.close()
    def call(self,path,method="GET",data=None):
        hdr={"Content-Type":"application/json"}
        if self.token:hdr["X-Rattle-Session"]=self.token
        req=request.Request(f"http://127.0.0.1:{self.port}"+path,data=None if data is None else json.dumps(data).encode(),headers=hdr,method=method)
        try:r=opener.open(req,timeout=5)
        except error.HTTPError as exc:r=exc
        with r:
            raw=r.read()
            return r.code,json.loads(raw) if raw and "json" in r.headers.get("Content-Type","") else None
    def run(self,project):
        code,j=self.call("/api/jobs","POST",{"workspace":project,"adapterId":"node-test"})
        assert code==202
        for _ in range(200):
            _,r=self.call("/api/jobs/"+j["id"])
            if r["phase"]=="Finished":return r
            time.sleep(.05)
        raise RuntimeError("job timeout")
with smoke_tempdir(prefix="rattle-upgrade-") as d:
    base=Path(d);a=base/"old";b=base/"new";ma=unpack(old,a);mb=unpack(new,b)
    check("two different exact package versions",ma["version"]!=mb["version"] and ma["commit"]!=mb["commit"])
    root=base/"Bản thử nâng cấp";install(a,root);ws=root/"workspaces";va=root/"versions"/ma["version"]
    project="Dự án nâng cấp";file="sample.test.cjs"
    query="?workspace="+quote(project)+"&path="+quote(file)
    text="const {test}=require('node:test');const a=require('node:assert/strict');test('before upgrade',()=>a.equal(1,1));"
    with Server(va,ws) as s:
        check("old creates real project",s.call("/api/editor/project","POST",{"name":project})[0]==201)
        code,saved=s.call("/api/editor/file","POST",{"workspace":project,"path":file,"text":text,"revision":None})
        check("old saves exact file and revision",code==201 and saved["historyRecorded"] and (ws/project/file).read_text(encoding="utf8")==text)
        oldjob=s.run(project)
        check("old records real Node result",oldjob["assessment"]["status"]=="Passed" and oldjob["assessment"]["total"]==1)
    backup=base/"untouched-workspace-backup";shutil.copytree(ws,backup)
    baseline=tree(backup);old_version=tree(va)
    install(b,root);vb=root/"versions"/mb["version"]
    check("side-by-side upgrade leaves old version unchanged",tree(va)==old_version and vb.is_dir())
    check("new installer preserves exact workspace bytes",tree(ws)==baseline)
    with Server(vb,ws) as s:
        code,opened=s.call("/api/editor/file"+query)
        check("new opens old file revision",code==200 and opened["text"]==text and opened["revision"]==saved["file"]["revision"])
        code,history=s.call("/api/editor/history"+query)
        check("new reads old revision history",code==200 and len(history)==1)
        code,j=s.call("/api/jobs/"+oldjob["id"])
        check("new reads old finished job and evidence",code==200 and j["assessment"]["status"]=="Passed" and j["process"]["standardOutput"]==oldjob["process"]["standardOutput"])
        revised=text.replace("before upgrade","after upgrade")
        code,update=s.call("/api/editor/file","PUT",{"workspace":project,"path":file,"text":revised,"revision":opened["revision"]})
        check("new saves a new revision",code==200 and update["historyRecorded"] and update["file"]["revision"]!=opened["revision"] and (ws/project/file).read_text(encoding="utf8")==revised)
        newjob=s.run(project)
        check("new runs real Node test after upgrade",newjob["assessment"]["status"]=="Passed" and newjob["id"]!=oldjob["id"] and "after upgrade" in newjob["process"]["standardOutput"])
        slow="interrupted-fixture"
        assert s.call("/api/editor/project","POST",{"name":slow})[0]==201
        code,_=s.call("/api/editor/file","POST",{"workspace":slow,"path":"slow.test.cjs","text":"const {test}=require('node:test');test('slow',()=>new Promise(r=>setTimeout(r,30000)));","revision":None})
        assert code==201
        code,running=s.call("/api/jobs","POST",{"workspace":slow,"adapterId":"node-test"})
        assert code==202
        for _ in range(200):
            _,interrupted=s.call("/api/jobs/"+running["id"])
            if interrupted["phase"]=="Running":break
            time.sleep(.05)
        else:raise AssertionError("slow fixture did not start")
        check("real slow job was running before abrupt app exit",interrupted["phase"]=="Running" and interrupted["assessment"] is None)
    # Server.__exit__ kills only this disposable process tree, not a live app.
    with Server(vb,ws) as s:
        code,_=s.call("/api/jobs/"+running["id"])
        check("interrupted job is absent, never false PASS or running",code==404)
        code,old_result=s.call("/api/jobs/"+oldjob["id"])
        code2,new_result=s.call("/api/jobs/"+newjob["id"])
        check("finished jobs survive abrupt restart",code==200 and code2==200 and old_result["assessment"]["status"]=="Passed" and new_result["assessment"]["status"]=="Passed")
        resumed=s.run(project)
        check("new actual test can run after interruption",resumed["assessment"]["status"]=="Passed" and resumed["id"]!=newjob["id"])
    check("rollback backup remains untouched",tree(backup)==baseline)
print(f"UPGRADE SMOKE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
