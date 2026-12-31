"""Machine-checked invariant, termination and non-vacuous contract witnesses."""
import json, os, socket, subprocess, tempfile, time, sys, shutil, hashlib
from pathlib import Path
from urllib import request,error
ROOT=Path(__file__).resolve().parents[1]
DLL=ROOT/"src/RattleStudio.Api/bin/Release/net10.0/RattleStudio.Api.dll"
opener=request.build_opener(request.ProxyHandler({}))
if not os.getenv("RATTLE_STUDIO_RATTLE_ROOT"):raise RuntimeError("Configure actual Rattle toolchain")
expected_sha=os.environ["RATTLE_STUDIO_RATTLE_SHA256"].lower()
expected_stage=os.environ["RATTLE_STUDIO_RATTLE_STAGE"]
passed=0
results=[]
def check(name,condition):
    global passed
    if not condition:raise AssertionError(name)
    passed+=1
    print("PASS",name,flush=True)
with tempfile.TemporaryDirectory(prefix="rattle-proof-http-") as d:
    root=Path(d)
    for name in ("loop-good","loop-wrong","loop-nontermination"):
        shutil.copytree(ROOT/"tests/fixtures"/name,root/name)
    (root/"empty").mkdir()
    shutil.copytree(root/"loop-good",root/"loop-invalid")
    (root/"loop-invalid/src/lib.rt").write_bytes(b"@ invalid syntax\n")
    def expected_snapshot(folder):
        files=[{"path":p.relative_to(folder).as_posix(),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
            for part in ("src","specs","proofs","lemmas") if (folder/part).exists()
            for p in (folder/part).rglob("*") if p.is_file()]
        files.sort(key=lambda f:f["path"])
        manifest="".join(f'{f["sha256"]}  {f["path"]}\n' for f in files).encode("utf8")
        return {"sourceSha":hashlib.sha256(manifest).hexdigest(),"files":files}
    with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token=None
    def call(path,method="GET",data=None,authorized=True,timeout=30):
        headers={}
        if token and authorized:headers["X-Rattle-Session"]=token
        if data is not None:headers["Content-Type"]="application/json"
        req=request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers=headers)
        try:response=opener.open(req,timeout=timeout)
        except error.HTTPError as exc:response=exc
        with response:
            raw=response.read()
            return response.code,json.loads(raw) if raw and "json" in response.headers.get("Content-Type","") else None
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(["dotnet",str(DLL)],env=dict(os.environ,RATTLE_STUDIO_PORT=str(port),RATTLE_STUDIO_WORKSPACE_ROOT=str(root)),stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    status,session=call("/api/session",authorized=False)
                    if status==200:token=session["token"];break
                except OSError:pass
                time.sleep(.1)
            else:raise RuntimeError("API unavailable")
            code,avail=call("/api/rattle/engine")
            print("actual compiler probe",json.dumps(avail),flush=True)
            check("actual compiler fingerprint and stage",code==200 and avail["ready"] and avail["compilerSha"]==expected_sha and avail["stage"]==expected_stage)
            check("unauthorized Rattle proof blocked",call("/api/proofs/rattle","POST",{"workspace":"loop-good"},authorized=False)[0]==401)
            check("invalid traversal rejected",call("/api/proofs/rattle","POST",{"workspace":"../outside"})[0]==400)
            check("missing main library source rejected",call("/api/proofs/rattle","POST",{"workspace":"empty"})[0]==400)
            query="/api/rattle/source?workspace="
            check("manifest endpoint authorization",call(query+"loop-template",authorized=False)[0]==401)
            check("manifest endpoint traversal",call(query+"..%2Foutside")[0]==400)
            check("missing main source not a valid manifest",call(query+"empty")[0]==404)
            create="/api/editor/project"
            check("template creation requires session",call(create,"POST",{"name":"denied-template","template":"loop"},authorized=False)[0]==401 and not (root/"denied-template").exists())
            check("unknown template creates no workspace",call(create,"POST",{"name":"unknown-template","template":"not-supported"})[0]==400 and not (root/"unknown-template").exists())
            check("template path traversal rejected",call(create,"POST",{"name":"../escape","template":"loop"})[0]==400)
            check("create loop template",call(create,"POST",{"name":"loop-template","template":"loop"})[0]==201)
            check("exact embedded loop bytes",call(query+"loop-template")==(200,expected_snapshot(ROOT/"tests/fixtures/loop-good")))
            check("create arithmetic template",call(create,"POST",{"name":"arithmetic-template","template":"arithmetic"})[0]==201)
            check("exact embedded arithmetic bytes",call(query+"arithmetic-template")==(200,expected_snapshot(ROOT/"tests/fixtures/correctness-good")))
            check("duplicate template name cannot replace prior files",call(create,"POST",{"name":"loop-template","template":"arithmetic"})[0]==409 and call(query+"loop-template")==(200,expected_snapshot(ROOT/"tests/fixtures/loop-good")))
            check("no visible partial template",not list(root.glob(".rattle-studio-create-*")))
            before=expected_snapshot(root/"loop-template")
            check("independent computation of manifest",call(query+"loop-template")==(200,before))
            if "--probe-only" not in sys.argv:
                timeout=int(os.getenv("RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS","1800"))+60
                for name,want in [("loop-template","CheckedLibrary"),("loop-wrong","Rejected"),("loop-nontermination","Rejected"),("loop-invalid","Indeterminate")]:
                    status,result=call("/api/proofs/rattle","POST",{"workspace":name},timeout=timeout)
                    results.append(result)
                    print(name,json.dumps(result,ensure_ascii=False),flush=True)
                    check(name+" "+want,status==200 and result["status"]==want and result["scope"]=="whole-library" and result["compilerSha"]==expected_sha and result["stage"]==expected_stage)
                    check(name+" snapshot bound to exact files and pin",result["snapshot"]==expected_snapshot(root/name) and result["sourceSha"]==result["snapshot"]["sourceSha"] and result["upstreamPin"]==avail["upstreamPin"])
                    if want=="CheckedLibrary":
                        check("actual theorem and typing SHA hashes",all(len(result.get(k) or "")==64 for k in ["theoremSha","typingSha","sourceSha"]) and result["exitCode"]==0)
                    elif want=="Rejected":
                        detail=result["detail"]
                        check("actual counterexample, not infrastructure error",result["exitCode"]==1 and "The hypotheses hold, and the goal fails" in detail)
                        if name=="loop-wrong":
                            check("invariant step rejected", "iterative_add" in detail and "loop-remaining-preserved" in detail)
                        else:
                            check("termination measure rejected", "iterative_add" in detail and "loop-remaining-smaller" in detail)
                    else:
                        check("syntax error is not counterexample or proof",result["status"]=="Indeterminate" and not result["theoremSha"] and not result["typingSha"])
                check("different user source fingerprints",len({r["sourceSha"] for r in results})==len(results))
                good=root/"loop-template"
                proof=good/"proofs/Lib.antt"
                original=proof.read_bytes()
                proof.write_bytes(original+b"\n")
                after=expected_snapshot(good)
                check("proof file change invalidates prior snapshot",after["sourceSha"]!=before["sourceSha"] and call(query+"loop-template")==(200,after) and results[0]["snapshot"]==before)
                proof.write_bytes(original)
                check("restored exact bytes match proof hash",call(query+"loop-template")==(200,before))
                extra=good/"src/extra.rt"
                extra.write_bytes(b"// additional source\n")
                check("added source changes scope hash",call(query+"loop-template")==(200,expected_snapshot(good)) and expected_snapshot(good)["sourceSha"]!=before["sourceSha"])
                extra.unlink()
                invalid=good/"src/unsupported.txt"
                invalid.write_text("not Rattle")
                check("unsupported source not silently omitted",call(query+"loop-template")[0]==400)
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            target=ROOT/"artifacts/loop-proof-results.json"
            target.parent.mkdir(exist_ok=True)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
print(f"LOOP PROOF TOTAL {passed} PASS {passed} FAIL 0",flush=True)
