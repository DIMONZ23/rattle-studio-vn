"""Local synthetic tamper tests; the full acceptance wrapper separately verifies actual engine and ZIP."""
import hashlib,importlib.util,json,tempfile,zipfile,copy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("handoff",ROOT/"scripts/prepare-release-handoff.py")
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
passed=0
def check(label,condition):
    global passed
    if not condition:raise AssertionError(label)
    passed+=1;print("PASS",label,flush=True)
def rejected(action):
    try:action()
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile):return True
    return False
def save(path,value):path.write_text(json.dumps(value),encoding="utf8")
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def checksum(path):Path(str(path)+".sha256").write_text(h.digest(path)+"  "+path.name+"\n",encoding="ascii")
with tempfile.TemporaryDirectory(prefix="handoff-tests-") as d:
    root=Path(d);folder=root/"gate";folder.mkdir()
    commit="1"*40;version="0.2.0-rc.99"
    engine=root/"RattleEngineVN-linux-x64.tar.gz";engine.write_bytes(b"synthetic, not an engine");checksum(engine)
    ref={"fileName":engine.name,"sha256":h.digest(engine),"platform":"linux-x64","stage":"final",
         "upstreamPin":"2"*40,"compilerSha256":"3"*64,"anttSha256":"4"*64}
    z=root/f"RattleStudioVN-{version}-win-x64.zip"
    files={name:b"synthetic placeholder" for name in ("app/RattleStudio.Api.exe","Install.ps1","Start-Studio.ps1","Verify-Package.ps1","README.md","ENGINE-README.md")}
    manifest={"product":"Rattle Studio VN","version":version,"commit":commit,"rid":"win-x64","runtime":"10.0.16",
              "selfContained":True,"engineBundled":False,"kind":"candidate","engineArtifact":ref,
              "files":[{"path":k,"bytes":len(v),"sha256":hash_bytes(v)} for k,v in files.items()]}
    def make_zip(meta=None,extra=None):
        with zipfile.ZipFile(z,"w") as archive:
            for name,data in files.items():archive.writestr(name,data)
            archive.writestr("manifest.json",json.dumps(meta or manifest))
            if extra:archive.writestr(extra,b"unexpected")
        checksum(z)
    make_zip()
    summary={"schemaVersion":1,"commit":commit,"dirty":False,"complete":True,"passed":h.REGRESSION,"total":h.REGRESSION,
             "groups":[{"suite":name,"passed":n,"total":n} for name,n in h.GROUPS.items()]}
    acceptance={"schemaVersion":1,"commit":commit,"version":version,"complete":True,"regressionPassed":h.REGRESSION,
                "packagePassed":h.PACKAGE,"upgradePassed":h.UPGRADE,"archiveSha256":h.digest(z),"engineSha256":h.digest(engine)}
    for key,(name,contract) in h.EVIDENCE_FILES.items():
        identity={"schemaVersion":1,"contract":contract,"language":"javascript","scope":"whole-library","modelSourceSha":"5"*64,
                  "compilerSha":ref["compilerSha256"],"stage":"final","pin":ref["upstreamPin"],"theoremSha":"6"*64,"typingSha":"7"*64,
                  "implementationPath":"implementation.mjs","implementationSha":"8"*64,"harnessSha":"9"*64,"runtimeVersion":"v22.0.0","outputSha":"a"*64,"checkedPairs":65536,"mismatches":0}
        eid=hash_bytes(json.dumps(identity,separators=(",",":"),ensure_ascii=True).encode());acceptance[key]=eid
        source={"path":identity["implementationPath"],"sha256":identity["implementationSha"]};snap={"modelSourceSha":identity["modelSourceSha"],"implementation":source}
        save(folder/name,[{"status":"ReferenceProofAndRuntimeMatch","replayStatus":"NotRequested","contract":contract,"language":"javascript","evidenceId":eid,
             "before":snap,"after":snap,"modelProof":{"status":"CheckedLibrary","stage":"final","scope":"whole-library","compilerSha":ref["compilerSha256"],"upstreamPin":ref["upstreamPin"],"exitCode":0,"sourceSha":identity["modelSourceSha"],"theoremSha":identity["theoremSha"],"typingSha":identity["typingSha"],"logPath":"/private/log"},
             "runtimeTest":{"status":"MatchedFiniteDomain","contract":contract,"language":"javascript","expectedPairs":65536,"checkedPairs":65536,"mismatches":0,"exitCode":0,"source":source,"modelSourceSha":identity["modelSourceSha"],"harnessSha":identity["harnessSha"],"runtimeVersion":identity["runtimeVersion"],"outputSha":identity["outputSha"]},
             "portableEvidence":{"schemaVersion":1,"evidenceId":eid,"identity":identity}}])
    def restore():
        make_zip();acceptance["archiveSha256"]=h.digest(z)
        save(folder/"acceptance.json",acceptance);save(folder/"summary.json",summary)
        (folder/"package.log").write_text(f"PACKAGE SMOKE TOTAL {h.PACKAGE} PASS {h.PACKAGE} FAIL 0\n",encoding="utf8")
        (folder/"upgrade.log").write_text(f"UPGRADE SMOKE TOTAL {h.UPGRADE} PASS {h.UPGRADE} FAIL 0\n",encoding="utf8")
    def validate():return h.validate(folder,z,engine,commit,engine_reader=lambda _:ref)
    restore();result=validate();out=root/"handoff";h.write_handoff(out,result)
    check("validated synthetic handoff exact metadata and sanitized notes",result["commit"]==commit and result["packageFiles"]==6 and set(p.name for p in out.iterdir())=={"SHA256SUMS","RELEASE-NOTES.md","release-handoff.json"} and all(str(root) not in p.read_text(encoding="utf8") and "/private/log" not in p.read_text(encoding="utf8") for p in out.iterdir()))
    check("existing handoff cannot be overwritten",rejected(lambda:h.write_handoff(out,result)) and json.loads((out/"release-handoff.json").read_text(encoding="utf8"))==result)
    (folder/"acceptance.json").write_text('{"schemaVersion":1,"schemaVersion":1}',encoding="utf8")
    check("duplicate JSON key rejected",rejected(validate));restore()
    save(folder/"summary.json",dict(summary,dirty=True))
    check("dirty regression rejected",rejected(validate));restore()
    save(folder/"acceptance.json",dict(acceptance,commit="f"*40))
    check("mismatched acceptance commit rejected",rejected(validate));restore()
    save(folder/"acceptance.json",dict(acceptance,packagePassed=h.PACKAGE-1))
    check("incomplete gate rejected",rejected(validate));restore()
    altered=copy.deepcopy(summary);altered["groups"].pop()
    save(folder/"summary.json",altered)
    check("missing regression group rejected",rejected(validate));restore()
    (folder/"package.log").write_text("PACKAGE SMOKE TOTAL 75 PASS 74 FAIL 1\n",encoding="utf8")
    check("package log mismatch rejected",rejected(validate));restore()
    (folder/"upgrade.log").unlink()
    check("missing upgrade log rejected",rejected(validate));restore()
    with z.open("ab") as stream:stream.write(b"tampered")
    check("archive tamper rejected before ZIP parsing",rejected(validate));restore()
    make_zip(dict(manifest,engineArtifact=dict(ref,compilerSha256="b"*64)));save(folder/"acceptance.json",dict(acceptance,archiveSha256=h.digest(z)))
    check("mismatched engine reference rejected even with new archive digest",rejected(validate));restore()
    make_zip(dict(manifest,commit="f"*40));save(folder/"acceptance.json",dict(acceptance,archiveSha256=h.digest(z)))
    check("mismatched package commit rejected even with new archive digest",rejected(validate));restore()
    make_zip(extra="undeclared.txt");save(folder/"acceptance.json",dict(acceptance,archiveSha256=h.digest(z)))
    check("undeclared ZIP member rejected",rejected(validate));restore()
    make_zip(extra="../escape.txt");save(folder/"acceptance.json",dict(acceptance,archiveSha256=h.digest(z)))
    check("traversal ZIP rejected without extraction",rejected(validate));restore()
    evidence=folder/h.EVIDENCE_FILES["allocationEvidenceId"][0];rows=json.loads(evidence.read_text(encoding="utf8"));rows[0]["runtimeTest"]["mismatches"]=1;save(evidence,rows)
    check("evidence with runtime mismatch rejected",rejected(validate))
print(f"RELEASE HANDOFF TOTAL {passed} PASS {passed} FAIL 0",flush=True)
