#!/usr/bin/env python3
"""Create a local release handoff from an exact, fully accepted candidate. Never publishes."""
import argparse
import hashlib
import json
import re
import stat
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
GROUPS={
    "SOURCE IDENTITY TOTAL":57,"TOTAL":57,"VSTEST INTEGRATION TOTAL":2,"API INTEGRATION TOTAL":17,
    "WORKSPACE HTTP TOTAL":24,"FRAMEWORK HTTP TOTAL":11,"ADAPTER READINESS TOTAL":2,"MAVEN HTTP TOTAL":5,
    "ANTT HTTP TOTAL":10,"ANTT INTEGRATION TOTAL":8,"RATTLE HTTP TOTAL":9,"FORMAL CORRECTNESS TOTAL":27,
    "LOOP PROOF TOTAL":36,"FRAMEWORK CONFORMANCE TOTAL":35,"CONTRACT EVIDENCE TOTAL":17,
    "EUCLIDEAN CONTRACT TOTAL":23,"INTERVAL CONTRACT TOTAL":24,"ALLOCATION CONTRACT TOTAL":25,
    "CLI EVIDENCE TOTAL":71,"MULTIRUNTIME TOTAL":14,"RELEASE HANDOFF TOTAL":15,"Chrome E2E":19,
}
REGRESSION=sum(GROUPS.values())
PACKAGE=75
UPGRADE=16
EVIDENCE_FILES={
    "evidenceId":("contract-evidence-results.json","iterative-add-u8-v1"),
    "euclideanEvidenceId":("euclidean-results.json","euclidean-divrem-u8-v1"),
    "intervalEvidenceId":("interval-results.json","interval-overlap-nibble-v1"),
    "allocationEvidenceId":("allocation-results.json","priority-allocation-u8-v1"),
}

def require(condition,message):
    if not condition:raise ValueError(message)

def unique_object(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,"duplicate JSON key")
        result[key]=value
    return result

def read_json(path,limit=16_000_000):
    require(path.stat().st_size<=limit,"metadata too large")
    return json.loads(path.read_bytes(),object_pairs_hook=unique_object)

def sha(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None

def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def sidecar(path,expected):
    require(sha(expected) and digest(path)==expected,"archive digest mismatch")
    require(Path(str(path)+".sha256").read_text(encoding="ascii").split()==[expected,path.name],"sidecar mismatch")

def exact_int(value,expected):
    return type(value) is int and value==expected

def validate_gate(folder,commit):
    result=read_json(folder/"acceptance.json")
    summary=read_json(folder/"summary.json")
    require(exact_int(result.get("schemaVersion"),1) and result.get("complete") is True and result.get("commit")==commit,"acceptance commit or completion mismatch")
    require(isinstance(result.get("version"),str) and re.fullmatch(r"\d+\.\d+\.\d+-[A-Za-z0-9][A-Za-z0-9.-]{0,39}",result["version"]),"invalid candidate version")
    require(exact_int(result.get("regressionPassed"),REGRESSION) and exact_int(result.get("packagePassed"),PACKAGE) and exact_int(result.get("upgradePassed"),UPGRADE),"acceptance counts mismatch")
    require(exact_int(summary.get("schemaVersion"),1) and summary.get("complete") is True and summary.get("dirty") is False and summary.get("commit")==commit,"regression commit or state mismatch")
    require(exact_int(summary.get("passed"),REGRESSION) and exact_int(summary.get("total"),REGRESSION),"regression count mismatch")
    groups=summary.get("groups")
    require(isinstance(groups,list) and len(groups)==len(GROUPS),"unexpected regression groups")
    observed={}
    for row in groups:
        name=row.get("suite")
        require(name in GROUPS and name not in observed and exact_int(row.get("passed"),GROUPS[name]) and exact_int(row.get("total"),GROUPS[name]),"incomplete or duplicate regression group")
        observed[name]=row["passed"]
    require(observed==GROUPS,"regression groups mismatch")
    for file,label,count in (("package.log","PACKAGE SMOKE TOTAL",PACKAGE),("upgrade.log","UPGRADE SMOKE TOTAL",UPGRADE)):
        path=folder/file
        require(path.stat().st_size<=4_000_000,"test log too large")
        matches=[line.strip() for line in path.read_text(encoding="utf8").splitlines() if line.startswith(label)]
        require(matches==[f"{label} {count} PASS {count} FAIL 0"],"package or upgrade result missing/inconsistent")
    for name in ("archiveSha256","engineSha256",*EVIDENCE_FILES):
        require(sha(result.get(name)),"invalid acceptance digest")
    return result

def verify_evidence(folder,accepted,engine):
    for key,(name,contract) in EVIDENCE_FILES.items():
        rows=read_json(folder/name)
        selected=[row for row in rows if row.get("evidenceId")==accepted[key] and
                  row.get("status")=="ReferenceProofAndRuntimeMatch" and row.get("replayStatus")=="NotRequested" and row.get("language")=="javascript"]
        require(len(selected)==1,"missing or ambiguous evidence")
        row=selected[0];proof=row["modelProof"];runtime=row["runtimeTest"];envelope=row["portableEvidence"];identity=envelope["identity"]
        require(row["contract"]==contract and proof["status"]=="CheckedLibrary" and proof["stage"]=="final" and proof["scope"]=="whole-library" and
                proof["compilerSha"]==engine["compilerSha256"] and proof["upstreamPin"]==engine["upstreamPin"] and proof["exitCode"]==0 and
                runtime["status"]=="MatchedFiniteDomain" and runtime["contract"]==contract and runtime["language"]=="javascript" and
                runtime["expectedPairs"]==runtime["checkedPairs"]==65536 and runtime["mismatches"]==0 and runtime["exitCode"]==0 and
                row["before"]==row["after"] and row["before"]["implementation"]==runtime["source"] and row["before"]["modelSourceSha"]==proof["sourceSha"]==runtime["modelSourceSha"],"evidence did not establish model and runtime")
        expected={"schemaVersion":1,"contract":contract,"language":"javascript","scope":proof["scope"],"modelSourceSha":proof["sourceSha"],
            "compilerSha":proof["compilerSha"],"stage":proof["stage"],"pin":proof["upstreamPin"],"theoremSha":proof["theoremSha"],"typingSha":proof["typingSha"],
            "implementationPath":runtime["source"]["path"],"implementationSha":runtime["source"]["sha256"],"harnessSha":runtime["harnessSha"],
            "runtimeVersion":runtime["runtimeVersion"],"outputSha":runtime["outputSha"],"checkedPairs":runtime["checkedPairs"],"mismatches":runtime["mismatches"]}
        require(identity==expected and envelope["schemaVersion"]==1 and envelope["evidenceId"]==accepted[key] and
                hashlib.sha256(json.dumps(expected,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()==accepted[key],"evidence digest mismatch")

def safe_member(name):
    if not isinstance(name,str) or not name or "\\" in name or ":" in name or any(ord(c)<32 for c in name):return False
    rel=PurePosixPath(name)
    return not rel.is_absolute() and rel.as_posix()==name and all(x not in ("",".","..") and x.strip()==x and not x.endswith(".") for x in rel.parts)

def verify_windows(archive,accepted,engine):
    sidecar(archive,accepted["archiveSha256"])
    require(archive.name==f'RattleStudioVN-{accepted["version"]}-win-x64.zip',"unexpected Windows asset filename")
    with zipfile.ZipFile(archive) as z:
        items=z.infolist()
        require(0<len(items)<=5000 and sum(i.file_size for i in items)<=2_000_000_000,"unexpected ZIP size/inventory")
        observed={};seen=set()
        for item in items:
            name=item.filename
            require(safe_member(name) and not item.is_dir() and not stat.S_ISLNK(item.external_attr>>16) and
                    name.casefold() not in seen and 0<=item.file_size<=200_000_000,"unsafe/duplicate ZIP member")
            seen.add(name.casefold());observed[name]=item
        require("manifest.json" in observed and observed["manifest.json"].file_size<=2_000_000,"package manifest missing or too large")
        manifest=json.loads(z.read("manifest.json"),object_pairs_hook=unique_object)
        require(manifest.get("product")=="Rattle Studio VN" and manifest.get("version")==accepted["version"] and manifest.get("commit")==accepted["commit"] and
                manifest.get("rid")=="win-x64" and manifest.get("runtime")=="10.0.16" and manifest.get("selfContained") is True and manifest.get("engineBundled") is False and manifest.get("kind")=="candidate","package identity mismatch")
        require(manifest.get("engineArtifact")==engine,"package engine reference mismatch")
        declared={}
        for entry in manifest["files"]:
            name=entry["path"];size=entry["bytes"];value=entry["sha256"]
            require(safe_member(name) and name not in declared and name!="manifest.json" and type(size) is int and size>=0 and sha(value),"invalid package file metadata")
            declared[name]=(size,value)
        require(set(observed)==set(declared)|{"manifest.json"} and {"app/RattleStudio.Api.exe","Install.ps1","Start-Studio.ps1","Verify-Package.ps1","README.md","ENGINE-README.md"}<=set(declared),"package inventory mismatch")
        for name,(size,value) in declared.items():
            require(observed[name].file_size==size,"ZIP member size mismatch")
            with z.open(name) as stream:require(hashlib.file_digest(stream,"sha256").hexdigest()==value,"ZIP member digest mismatch")
        return len(declared)

def read_engine(path):
    # Reuse the independent archive inventory, attribution and pinned binary checker.
    output=subprocess.check_output([sys.executable,str(ROOT/"scripts/verify-engine-bundle.py"),str(path)],encoding="utf8")
    return json.loads(output,object_pairs_hook=unique_object)

def validate(folder,windows,engine_archive,commit,engine_reader=read_engine):
    require(isinstance(commit,str) and re.fullmatch(r"[0-9a-f]{40}",commit),"invalid checkout commit")
    accepted=validate_gate(folder,commit)
    sidecar(engine_archive,accepted["engineSha256"])
    engine=engine_reader(engine_archive)
    require(engine.get("fileName")==engine_archive.name and engine.get("sha256")==accepted["engineSha256"] and engine.get("platform")=="linux-x64" and engine.get("stage")=="final","engine identity mismatch")
    require(engine_archive.name=="RattleEngineVN-linux-x64.tar.gz","unexpected engine asset filename")
    count=verify_windows(windows,accepted,engine)
    verify_evidence(folder,accepted,engine)
    return {"schemaVersion":1,"kind":"local-release-handoff","version":accepted["version"],"commit":commit,"proposedTag":"v"+accepted["version"],
            "regressionPassed":REGRESSION,"packagePassed":PACKAGE,"upgradePassed":UPGRADE,"packageFiles":count,
            "assets":[{"fileName":windows.name,"sha256":accepted["archiveSha256"]},{"fileName":engine_archive.name,"sha256":accepted["engineSha256"]}],
            "evidenceIds":{key:accepted[key] for key in EVIDENCE_FILES},"engine":engine}

def write_handoff(out,report):
    # No overwrite. Write the completion marker last. On an ordinary error remove only files we created.
    out.mkdir(exist_ok=False)
    created=[]
    try:
        assets=report["assets"];commit=report["commit"]
        sums="".join(f'{a["sha256"]}  {a["fileName"]}\n' for a in assets)
        notes=(f'# Rattle Studio VN {report["version"]}\n\n'
               f'Commit nghiệm thu: [{commit}](https://github.com/DIMONZ23/rattle-studio-vn/tree/{commit}).\n\n'
               '## Cài đặt\n\n'
               f'- Windows x64: file `{assets[0]["fileName"]}` (bộ cài self-contained).\n'
               f'- Engine Linux/WSL x64: file `{assets[1]["fileName"]}` (riêng).\n'
               '- Kiểm tra SHA-256 bằng SHA256SUMS trước khi cài; không dùng Source code ZIP/TAR làm bộ cài.\n'
               f'- Xem [hướng dẫn cài đặt](https://github.com/DIMONZ23/rattle-studio-vn/blob/{commit}/packaging/README.md).\n\n'
               '## Nghiệm thu cục bộ\n\n'
               f'- Hồi quy: {report["regressionPassed"]}/{report["regressionPassed"]} PASS.\n'
               f'- Package: {report["packagePassed"]}/{report["packagePassed"]} PASS.\n'
               f'- Nâng cấp/restart: {report["upgradePassed"]}/{report["upgradePassed"]} PASS.\n\n'
               'Các nhóm có test trùng, không cộng thành tổng độc lập. Proof của model Rattle và đối chiếu miền hữu hạn không chứng minh toàn bộ chương trình ngoài Rattle. Chưa kiểm tra Windows sạch thứ hai; chưa nghiệm thu GitHub-hosted workflow.\n\n'
               '## Tái lập\n\n'
               f'Source code ZIP/TAR tự sinh của GitHub chỉ là snapshot; để chạy gate cần Git clone sạch tại commit đầy đủ nêu trên, engine và bản trước đó. [Hướng dẫn tái lập](https://github.com/DIMONZ23/rattle-studio-vn/blob/{commit}/docs/release-handoff.md).\n\n'
               '## SHA-256\n\n'+"```text\n"+sums+"```\n")
        for name,data in (("SHA256SUMS",sums),("RELEASE-NOTES.md",notes),("release-handoff.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n")):
            path=out/name
            with path.open("x",encoding="utf8",newline="\n") as f:
                created.append(path);f.write(data)
    except Exception:
        for path in created:path.unlink(missing_ok=True)
        out.rmdir()
        raise

def clean_commit():
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,encoding="utf8").strip()
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,encoding="utf8").strip(),"clean committed Git checkout required")
    return commit

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("acceptance-dir","windows-zip","engine-archive","out"):parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    try:
        require(not args.out.exists(),"output directory already exists")
        commit=clean_commit()
        result=validate(args.acceptance_dir,args.windows_zip,args.engine_archive,commit)
        require(clean_commit()==commit,"checkout changed during handoff")
        write_handoff(args.out,result)
        print(json.dumps(result,ensure_ascii=False))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError,zipfile.BadZipFile) as ex:
        print("Release handoff rejected: "+type(ex).__name__,file=sys.stderr);return 1
    return 0

if __name__=="__main__":sys.exit(main())
