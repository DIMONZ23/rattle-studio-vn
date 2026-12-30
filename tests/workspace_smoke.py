"""Real API workspace tests; isolated disk and two server instances."""
import json, os, socket, subprocess, tempfile, time
from pathlib import Path
from urllib import request, error, parse

ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / "src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener = request.build_opener(request.ProxyHandler({}))
passed = 0

def check(name, condition):
    global passed
    if not condition:
        raise AssertionError(name)
    passed += 1
    print("PASS", name, flush=True)

class Server:
    def __init__(self, root):
        self.root = root
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
    def __enter__(self):
        self.token = None
        self.log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(["dotnet", str(DLL)], env=dict(os.environ,
            RATTLE_STUDIO_PORT=str(self.port), RATTLE_STUDIO_WORKSPACE_ROOT=str(self.root)),
            stdout=self.log, stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    status, result = self.call("/api/session", authorized=False)
                    if status == 200:
                        self.token=result["token"]
                        return self
                except OSError:
                    pass
                time.sleep(.1)
            raise RuntimeError("Server did not start")
        except BaseException:
            self.__exit__(None,None,None)
            raise
    def __exit__(self, *args):
        self.process.terminate()
        try: self.process.wait(timeout=10)
        except subprocess.TimeoutExpired: self.process.kill();self.process.wait()
        self.log.close()
    def call(self, endpoint, method="GET", body=None, authorized=True):
        headers={"Content-Type":"application/json"}
        if self.token and authorized: headers["X-Rattle-Session"]=self.token
        req=request.Request(f"http://127.0.0.1:{self.port}"+endpoint,
            data=json.dumps(body).encode() if body is not None else None,method=method,headers=headers)
        try: response=opener.open(req, timeout=5)
        except error.HTTPError as exc: response=exc
        with response:
            raw=response.read()
            return response.code,json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None

with tempfile.TemporaryDirectory(prefix="rattle-workspace-http-") as d:
    root=Path(d)
    (root/"demo").mkdir()
    source=root/"demo"/"hello.txt"
    source.write_text("Tiếng Việt đầu",encoding="utf8")
    def query(kind,path="hello.txt",workspace="demo"):
        return f"/api/editor/{kind}?"+parse.urlencode({"workspace":workspace,"path":path})
    def body(text,revision=None,path="hello.txt",workspace="demo"):
        return dict(workspace=workspace,path=path,text=text,revision=revision)
    with Server(root) as s:
        check("file API requires session",s.call(query("file"),authorized=False)[0]==401)
        check("project list and file discovery",s.call(query("files"))==(200,[{"path":"hello.txt","bytes":source.stat().st_size}]))
        status,a=s.call(query("file"))
        check("UTF-8 read exact",status==200 and a["text"]=="Tiếng Việt đầu")
        _,b=s.call(query("file"))
        check("independent readers share disk revision",a["revision"]==b["revision"])
        check("save requires revision",s.call("/api/editor/file","PUT",body("bad"))[0]==400)
        status,saved=s.call("/api/editor/file","PUT",body("Bản mới",a["revision"]))
        check("save writes actual disk and new revision",status==200 and saved["historyRecorded"] and source.read_text(encoding="utf8")=="Bản mới" and saved["file"]["revision"]!=a["revision"])
        check("stale save rejects without changing disk",s.call("/api/editor/file","PUT",body("stale",b["revision"]))[0]==409 and source.read_text(encoding="utf8")=="Bản mới")
        source.write_text("Sửa ngoài Studio",encoding="utf8")
        check("external edit rejected",s.call("/api/editor/file","PUT",body("draft",saved["file"]["revision"]))[0]==409 and source.read_text(encoding="utf8")=="Sửa ngoài Studio")
        _,external=s.call(query("file"))
        status,final=s.call("/api/editor/file","PUT",body("Đã lưu lần cuối",external["revision"]))
        check("save after explicit re-read",status==200 and final["historyRecorded"])
        check("traversal denied",s.call(query("file","../outside.txt"))[0]==400)
        check("missing file not found",s.call(query("file","missing.txt"))[0]==404)
        check("new project created",s.call("/api/editor/project","POST",{"name":"created"})==(201,{"name":"created"}) and (root/"created").is_dir())
        check("duplicate project not overwritten",s.call("/api/editor/project","POST",{"name":"created"})[0]==409)
        check("project traversal denied",s.call("/api/editor/project","POST",{"name":"../bad"})[0]==400)
        check("new file created",s.call("/api/editor/file","POST",body("mới",path="new.txt",workspace="created"))[0]==201 and (root/"created"/"new.txt").read_text(encoding="utf8")=="mới")
        check("existing new-file target protected",s.call("/api/editor/file","POST",body("wrong",path="new.txt",workspace="created"))[0]==409)
        # Persist a real finished Node.js job, both assessment and bounded evidence.
        (root/"created"/"sample.test.cjs").write_text("const {test}=require('node:test');test('workspace proof of run',()=>{});",encoding="utf8")
        status,job=s.call("/api/jobs","POST",{"workspace":"created","adapterId":"node-test"})
        if status!=202: raise AssertionError("job submit")
        for _ in range(200):
            status,completed=s.call("/api/jobs/"+job["id"])
            if status==200 and completed["phase"]=="Finished": break
            time.sleep(.05)
        else: raise AssertionError("job never finished")
        check("real completed job persisted",completed["assessment"]["status"]=="Passed" and "workspace proof of run" in completed["process"]["standardOutput"])
        assert (root/".rattle-studio-state"/"job-history.json").is_file()

    with Server(root) as s:
        status,result=s.call(query("file"))
        check("server restart reads actual bytes",status==200 and result["text"]=="Đã lưu lần cuối" and result["revision"]==final["file"]["revision"])
        status,history=s.call(query("history"))
        check("server restart retains save history",status==200 and len(history)==2 and history[0]["revision"]==result["revision"])
        status,restored=s.call("/api/jobs/"+job["id"])
        check("completed real job restored without rerun",status==200 and restored==completed)
        check("restored job cannot be cancelled",s.call("/api/jobs/"+job["id"]+"/cancel","POST",{})[0]==409)
        check("job history readiness",s.call("/api/health")[1]["jobHistoryStorage"]=="persistent")
        with Server(root) as concurrent:
            check("second server cannot overwrite job history",concurrent.call("/api/health")[1]["jobHistoryStorage"]=="unavailable")
    history_file=root/".rattle-studio-state"/"job-history.json"
    history_file.write_text("corrupt",encoding="utf8")
    with Server(root) as s:
        check("corrupt history flagged not erased",s.call("/api/health")[1]["jobHistoryStorage"]=="unavailable" and history_file.read_text(encoding="utf8")=="corrupt")

print(f"WORKSPACE HTTP TOTAL {passed} PASS {passed} FAIL 0",flush=True)
