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
    def call(path,method="GET",body=None,timeout=5):
        h={"Content-Type":"application/json"}
        if token:h["X-Rattle-Session"]=token
        with opener.open(request.Request(base+path,data=json.dumps(body).encode() if body else None,method=method,headers=h),timeout=timeout) as r:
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
            # Real multi-runtime CLI and portable integrity checks.
            interval="interval-overlap-nibble-v1"
            batch_file=root/"batch.json"
            args=["--workspace","interval","--contract",interval,"--port",port]
            check("batch rejects single-language option",status(cli("batch",*args,"--language","javascript"),2,"InvalidArguments"))
            check("batch explicit contract required",status(cli("batch","--workspace","interval","--port",port),2,"ContractRequired"))
            check("batch creates real reference workspace",call("/api/editor/project","POST",{"name":"interval","template":"interval"})[0]==201)
            r=cli("batch",*args,"--out",batch_file)
            check("batch fresh actual proof and three runtime results",status(r,0,"ReferenceProofAndRuntimeMatch") and batch_file.is_file())
            original_batch=batch_file.read_bytes();b=json.loads(original_batch)
            def batch_digest(value):
                return hashlib.sha256(("rattle-multi-runtime-v1\n"+value["contract"]+"\n"+"\n".join(row["evidenceId"] for row in value["runs"])).encode()).hexdigest()
            ids={row["identity"]["language"]:row["evidenceId"] for row in b["runs"]}
            check("batch independent composite and row digests",b["batchId"]==r[1]["batchId"]==batch_digest(b) and ids==r[1]["evidenceIds"] and len(ids)==3 and all(row["evidenceId"]==digest(row["identity"]) and row["identity"]["checkedPairs"]==65536 for row in b["runs"]))
            check("batch artifact excludes token and local paths",set(b)=={"schemaVersion","kind","contract","batchId","runs"} and token.encode() not in original_batch and str(workspace).encode() not in original_batch and b'"target"' not in original_batch)
            check("batch offline integrity only",status(cli("batch-inspect","--evidence",batch_file),0,"IntegrityMatchedOnly"))
            check("single and batch envelopes are not interchangeable",status(cli("inspect","--evidence",batch_file),5,"InvalidEvidence") and status(cli("batch-inspect","--evidence",evidence),5,"InvalidEvidence"))
            batch_replay=["batch-replay","--workspace","interval","--evidence",batch_file,"--port",port]
            check("batch actual replay matches all three",status(cli(*batch_replay),0,"Matched") and batch_file.read_bytes()==original_batch)
            check("batch existing file cannot be overwritten",status(cli("batch",*args,"--out",batch_file),5,"OutputNotAvailable") and batch_file.read_bytes()==original_batch)
            bad=root/"bad-batch.json"
            def write_bad(value):bad.write_text(json.dumps(value),encoding="utf8")
            b["runs"].reverse();b["batchId"]=batch_digest(b);write_bad(b)
            check("reordered runtimes rejected even with recomputed digest",status(cli("batch-inspect","--evidence",bad),5,"InvalidEvidence"))
            b=json.loads(original_batch);b["runs"].pop();b["batchId"]=batch_digest(b);write_bad(b)
            check("partial batch rejected even with recomputed digest",status(cli("batch-inspect","--evidence",bad),5,"InvalidEvidence"))
            b=json.loads(original_batch);b["runs"][1]["identity"]["theoremSha"]="0"*64;b["runs"][1]["evidenceId"]=digest(b["runs"][1]["identity"]);b["batchId"]=batch_digest(b);write_bad(b)
            check("mixed proof identities rejected despite recomputed digests",status(cli("batch-inspect","--evidence",bad),5,"InvalidEvidence"))
            bad.write_bytes(original_batch.replace(b'"schemaVersion": 1',b'"schemaVersion": 1, "schemaVersion": 1',1))
            check("batch duplicate key rejected",status(cli("batch-inspect","--evidence",bad),5,"InvalidEvidence"))
            py=workspace/"interval/implementation.py";py_bytes=py.read_bytes()
            try:
                py.write_bytes(py_bytes+b"\n# same behavior, changed identity\n")
                check("batch replay rejects changed source identity",status(cli(*batch_replay),3,"Different"))
                py.write_bytes(py_bytes.replace(b"return sum(1 for x in range(16) if s1 <= x < e1 and s2 <= x < e2)",b"return 0"))
                failed=root/"failed-batch.json";r=cli("batch",*args,"--out",failed)
                check("batch mutant never publishes a partial artifact",status(r,3,"RuntimeMismatch") and r[1]["language"]=="python" and r[1]["counterexample"] is not None and not failed.exists() and r[1].get("batchId") is None)
            finally:py.write_bytes(py_bytes)
            check("batch original source restores identical result",status(cli(*batch_replay),0,"Matched"))
            # Browser/CLI consume exactly the same format. Preserve raw bytes for duplicate-key checks.
            def inspect_raw(data,auth=True):
                h={"Content-Type":"application/json"}
                if auth:h["X-Rattle-Session"]=token
                req=request.Request(base+"/api/contracts/portable-inspect",data=data,headers=h,method="POST")
                try:r=opener.open(req,timeout=10)
                except error.HTTPError as exc:r=exc
                with r:
                    raw=r.read()
                    return r.code,json.loads(raw) if raw and "json" in r.headers.get("Content-Type","") else None
            check("portable inspection requires session",inspect_raw(original,False)[0]==401)
            check("portable inspection rejects oversized raw request",inspect_raw(b" "*65537)[0]==413)
            check("portable inspection rejects malformed JSON",inspect_raw(b'{"schemaVersion":')[0]==400)
            check("portable inspection rejects duplicate keys",inspect_raw(original_batch.replace(b'"schemaVersion": 1',b'"schemaVersion": 1, "schemaVersion": 1',1))[0]==400)
            inspect_status,inspected=inspect_raw(original)
            check("single CLI evidence imports with integrity only",inspect_status==200 and inspected["status"]=="IntegrityMatchedOnly" and inspected["kind"]=="single" and inspected["evidenceId"]==json.loads(original)["evidenceId"] and "modelProof" not in inspected)
            inspect_status,inspected=inspect_raw(original_batch)
            check("batch CLI evidence imports with all three IDs",inspect_status==200 and inspected["status"]=="IntegrityMatchedOnly" and inspected["kind"]=="multi-runtime" and inspected["evidenceIds"]==ids and inspected["batchId"]==json.loads(original_batch)["batchId"])
            mixed=json.loads(original_batch);mixed["runs"][1]["identity"]["theoremSha"]="0"*64;mixed["runs"][1]["evidenceId"]=digest(mixed["runs"][1]["identity"]);mixed["batchId"]=batch_digest(mixed)
            check("raw API rejects self-consistent mixed proof identities",inspect_raw(json.dumps(mixed).encode())[0]==400)
            single_code,single=call("/api/contracts/check","POST",{"workspace":"division","language":"javascript","contract":CONTRACT},timeout=1860)
            check("actual single API includes exact CLI envelope",single_code==200 and single["portableEvidence"]==json.loads(original))
            browser_file=root/"browser-single.json";browser_file.write_text(json.dumps(single["portableEvidence"]),encoding="utf8")
            check("CLI accepts browser single envelope",status(cli("inspect","--evidence",browser_file),0,"IntegrityMatchedOnly"))
            batch_code,batch_result=call("/api/contracts/batch","POST",{"workspace":"interval","contract":interval},timeout=2040)
            check("actual batch API includes exact CLI envelope",batch_code==200 and batch_result["portableEvidence"]==json.loads(original_batch))
            browser_batch=root/"browser-batch.json";browser_batch.write_text(json.dumps(batch_result["portableEvidence"]),encoding="utf8")
            check("CLI accepts browser batch envelope",status(cli("batch-inspect","--evidence",browser_batch),0,"IntegrityMatchedOnly"))
            py.write_bytes(py_bytes.replace(b"return sum(1 for x in range(16) if s1 <= x < e1 and s2 <= x < e2)",b"return 0"))
            try:
                _,bad_result=call("/api/contracts/batch","POST",{"workspace":"interval","contract":interval},timeout=2040)
                check("failing actual batch exposes no portable envelope",bad_result["status"]=="RuntimeMismatch" and "portableEvidence" not in bad_result)
            finally:py.write_bytes(py_bytes)
            # One real campaign executes fresh proof + all runtimes per named trusted workspace.
            manifest=root/"campaign.json";report=root/"campaign-report.json"
            allocation_contract="priority-allocation-u8-v1"
            def write_manifest(entries):
                manifest.write_text(json.dumps({"schemaVersion":1,"entries":entries}),encoding="utf8")
            def campaign(*extra):return cli("campaign","--manifest",manifest,"--port",port,*extra)
            check("campaign requires manifest",status(cli("campaign"),2,"ManifestRequired"))
            manifest.write_bytes(b" "*32769)
            check("campaign rejects oversized manifest",status(campaign(),5,"InvalidManifest"))
            manifest.write_bytes(b'{"schemaVersion":1,"schemaVersion":1,"entries":[]}')
            check("campaign rejects duplicate keys",status(campaign(),5,"InvalidManifest"))
            write_manifest([{"workspace":"division","contract":CONTRACT,"url":"http://example.invalid"}])
            check("campaign rejects external endpoint field",status(campaign(),5,"InvalidManifest"))
            write_manifest([{"workspace":"../other","contract":CONTRACT}])
            check("campaign rejects traversal before execution",status(campaign(),5,"InvalidManifest"))
            write_manifest([{"workspace":"division","contract":CONTRACT},{"workspace":"Division","contract":CONTRACT}])
            check("campaign rejects duplicate workspace",status(campaign(),5,"InvalidManifest"))
            write_manifest([{"workspace":"division","contract":"unknown"}])
            check("campaign rejects unknown contract",status(campaign(),5,"InvalidManifest"))
            write_manifest([{"workspace":"division","contract":CONTRACT,"expectedBatchId":"A"*64}])
            check("campaign rejects malformed expected ID",status(campaign(),5,"InvalidManifest"))
            check("campaign creates allocation reference",call("/api/editor/project","POST",{"name":"allocation","template":"allocation"})[0]==201)
            expected_fixture={"implementation.mjs":"ec79465e076898af5a7d28646ab05507a2a522afe7d1d6f39880c66736ae4a4c",
                "implementation.py":"f9845c8edbdb54cced03fa2d1a1573d1e0c22873b7fcf10c218b04595f8cbe86",
                "implementation.cs":"c268ec36658fd51662f2c2b2a1f06ff91377d56a2482e7a21f22ab30f881a86c"}
            check("allocation fixture exact LF bytes independent of checkout",all(hashlib.sha256((workspace/"allocation"/name).read_bytes()).hexdigest()==sha for name,sha in expected_fixture.items()))
            entries=[{"workspace":"addition","contract":ADD},{"workspace":"division","contract":CONTRACT},
                {"workspace":"interval","contract":interval},{"workspace":"allocation","contract":allocation_contract}]
            write_manifest(entries);r=campaign("--out",report)
            check("campaign all four actual contracts match",status(r,0,"AllMatched") and r[1]["total"]==r[1]["passed"]==4 and r[1]["mismatches"]==r[1]["notEstablished"]==0 and [row["workspace"] for row in r[1]["entries"]]==[row["workspace"] for row in entries])
            fresh=r[1];report_bytes=report.read_bytes()
            check("campaign report contains all twelve independently validated identities",json.loads(report_bytes)==fresh and all(row["evidence"]["batchId"]==batch_digest(row["evidence"]) and len(row["evidence"]["runs"])==3 and all(run["evidenceId"]==digest(run["identity"]) and run["identity"]["checkedPairs"]==65536 and run["identity"]["mismatches"]==0 for run in row["evidence"]["runs"]) for row in fresh["entries"]) and token.encode() not in report_bytes and str(workspace).encode() not in report_bytes)
            check("campaign cannot overwrite prior report",status(campaign("--out",report),5,"OutputNotAvailable") and report.read_bytes()==report_bytes)
            expected={row["workspace"]:row["evidence"]["batchId"] for row in fresh["entries"]}
            replay_entries=[dict(row,expectedBatchId=expected[row["workspace"]]) for row in entries[2:]]
            write_manifest(replay_entries);r=campaign()
            check("campaign fresh replay matches expected batch IDs",status(r,0,"AllMatched") and all(row["status"]=="Matched" and row["evidence"]["batchId"]==expected[row["workspace"]] for row in r[1]["entries"]))
            # Different exact bytes (same behavior), an actual counterexample, and wrong reference model.
            division_js=workspace/"division/implementation.mjs";division_src=division_js.read_bytes()
            failed_report=root/"campaign-fail.json"
            try:
                py.write_bytes(py_bytes+b"\n# same behavior, changed identity\n")
                division_js.write_bytes(division_src.replace(b"quotient * 256",b"0 * 256"))
                write_manifest([replay_entries[0],entries[1],{"workspace":"allocation","contract":ADD}])
                r=campaign("--out",failed_report)
                check("campaign aggregate preserves mismatch and not established counts",status(r,3,"Mismatch") and r[1]["passed"]==0 and r[1]["mismatches"]==2 and r[1]["notEstablished"]==1 and [row["status"] for row in r[1]["entries"]]==["Different","RuntimeMismatch","ReferenceModelMismatch"])
                check("campaign failed runs cannot expose false evidence",json.loads(failed_report.read_bytes())==r[1] and r[1]["entries"][0]["evidence"]["batchId"]!=expected["interval"] and r[1]["entries"][1]["evidence"] is None and r[1]["entries"][1]["counterexample"] is not None and r[1]["entries"][2]["evidence"] is None)
            finally:py.write_bytes(py_bytes);division_js.write_bytes(division_src)
            write_manifest([{"workspace":"allocation","contract":ADD}])
            check("campaign not-established-only exit code",status(campaign(),4,"NotEstablished"))
            print(f"CLI EVIDENCE TOTAL {passed} PASS {passed} FAIL 0",flush=True)
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
