#!/usr/bin/env python3
"""Package the exact verified Linux-x64 engine and its attribution, not a cache or a home directory."""
import argparse, gzip, hashlib, json, os, pathlib, re, shutil, subprocess, tarfile, tempfile, tomllib
from pathlib import Path, PurePosixPath

PIN="3237c1496bb7566637d2bacf51c67d8c984d4e56"
RATTLE_SHA="f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
ANTT_SHA="40a8837327537ea2c6ab5de2de92b5df1790169a48843c0b8b4e0515f44d6425"
LICENSE_NAMES=("LICENSE","LICENCE","COPYING","NOTICE","COPYRIGHT","UNLICENSE")
# Exact registry crates compiled in Stage0 and Stage2 build logs. Optional lockfile crates are not shipped.
COMPILED={("autocfg","1.5.0"),("itoa","1.0.18"),("libc","0.2.189"),("memchr","2.8.3"),
          ("num-bigint","0.4.6"),("num-integer","0.1.47"),("num-traits","0.2.19"),
          ("serde_core","1.0.229"),("serde_json","1.0.151"),("zmij","1.0.23")}
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def git(root,*args):return subprocess.check_output(["git","-C",str(root),*args])
def require(ok,reason):
    if not ok:raise RuntimeError(reason)
def license_path(p):
    return p.name.upper().startswith(LICENSE_NAMES) or p.name.upper().endswith(".NOTICE") or any(part.lower() in ("licenses","licences") for part in p.parts[:-1])
def safe_rel(p):
    require(not p.is_absolute() and all(x not in ("",".","..") and "\n" not in x and "\r" not in x and "\\" not in x for x in p.parts),"unsafe archive path")
    return p
def copy_file(source,dest):
    require(source.is_file() and not source.is_symlink(),f"not regular file: {source}")
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
def write(dest,data):
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--upstream",required=True,type=Path,help="root of the pinned upstream git checkout (contains rattle and antt)")
    parser.add_argument("--build-logs",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path,help="new .tar.gz file, must not exist")
    args=parser.parse_args()
    root=args.upstream.resolve(strict=True); upstream=root/"rattle"; logs=args.build_logs.resolve(strict=True)
    out=args.output.resolve(); side=Path(str(out)+".sha256")
    require(out.name.endswith(".tar.gz") and not out.exists() and not side.exists(),"new archive and sidecar required")
    require(git(root,"rev-parse","HEAD").decode().strip()==PIN and not git(root,"status","--porcelain"),"wrong upstream pin or dirty tracked source")
    for name in ("stage0-20261230","stage2-20261230","stage3-20261230","stage4-20261230","stage5-20261230","stage4-5-equality-20261230","stage4-5-20261230","final-proof-smoke-20261230"):
        require((logs/(name+".exit")).read_text().strip()=="0",f"{name} gate incomplete")
    require((logs/"final-proof-positive.exit").read_text().strip()=="0" and (logs/"final-proof-negative.exit").read_text().strip()=="1","missing actual proof")
    proof_log=(logs/"final-proof-smoke-20261230.log").read_text()
    require("The hypotheses hold, and the goal fails" in proof_log and "Build completed successfully, 22 total actions" in proof_log,"proof evidence mismatch")
    require(subprocess.run(["diff","--recursive","--brief",str(upstream/"build/stage4"),str(upstream/"build/stage5")],check=False).returncode==0,"Stage4/5 differ")
    bins={"bin/rattle":(upstream/"build/rattle",RATTLE_SHA),"bin/antt":(upstream/"build/cargo/release/antt",ANTT_SHA)}
    for name,(source,expected) in bins.items():require(sha(source)==expected,f"{name} hash mismatch")
    require(sha(upstream/"build/stage4/rattle")==sha(upstream/"build/stage5/rattle")==RATTLE_SHA,"final stage hashes differ")
    # Derive the exact external dependencies from actual compilation logs and compare to checked lockfiles.
    observed=set()
    for name in ("stage0-20261230.log","stage2-20261230.log"):
        for line in (logs/name).read_text().splitlines():
            m=re.fullmatch(r"\s*Compiling ([A-Za-z0-9_-]+) v([0-9][^ ]*)",line)
            if m:observed.add(m.groups())
    require(observed==COMPILED,"compiled registry dependency set mismatch")
    lockpaths=[upstream/"build/cargo/antt/Cargo.lock",upstream/"build/cargo/image/Cargo.lock"]
    lockpkgs={}
    for lock in lockpaths:
        for p in tomllib.loads(lock.read_text())["package"]:
            if p.get("source","").startswith("registry+"):
                k=(p["name"],p["version"])
                if k in lockpkgs:require(lockpkgs[k]["checksum"]==p["checksum"],"lock checksum disagreement")
                lockpkgs[k]=p
    crate_dirs=list((Path.home()/".cargo/registry/cache").glob("*"))
    project=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="rattle-engine-dist-") as d:
        stage=Path(d)
        for name,(source,_) in bins.items():copy_file(source,stage/name)
        for name in ("install-engine.sh","ENGINE-README.md"):
            copy_file(project/"packaging"/name,stage/name)
        # Include every tracked upstream license, copyright and notice, retaining the original relative path.
        tracked={PurePosixPath(os.fsdecode(raw)) for raw in git(root,"ls-files","-z").split(b"\0") if raw}
        upstream_count=0
        for rel in sorted(tracked,key=str):
            if not license_path(rel):continue
            safe_rel(rel);source=(root/rel).resolve(strict=True)
            require(source.is_relative_to(root) and PurePosixPath(source.relative_to(root).as_posix()) in tracked,"license outside tracked upstream")
            copy_file(source,stage/"licenses/upstream"/rel);upstream_count+=1
        for required in ("LICENSE","NOTICE","rattle/LICENSE","rattle/NOTICE","antt/LICENSE","antt/NOTICE.md","rattle/third_party/mimalloc/LICENSE"):
            require((stage/"licenses/upstream"/required).is_file(),f"missing upstream attribution {required}")
        crate_manifest=[]
        for name,version in sorted(observed):
            p=lockpkgs[(name,version)]
            matches=[base/(name+"-"+version+".crate") for base in crate_dirs if (base/(name+"-"+version+".crate")).is_file()]
            require(len(matches)>=1,f"missing crate {name} {version}")
            archive=matches[0];require(sha(archive)==p["checksum"],f"crate checksum mismatch {name}")
            prefix=PurePosixPath(name+"-"+version);count=0;declared=None
            with tarfile.open(archive,"r:gz") as t:
                for member in t:
                    rel=PurePosixPath(member.name)
                    if not member.isfile() or not rel.is_relative_to(prefix):continue
                    path=safe_rel(rel.relative_to(prefix))
                    if not license_path(path) and str(path)!="Cargo.toml":continue
                    require(member.size<=2*1024*1024,"license file too large")
                    data=t.extractfile(member).read()
                    if str(path)=="Cargo.toml":
                        meta=tomllib.loads(data.decode())["package"];declared=meta.get("license") or meta.get("license-file")
                    else:count+=1
                    write(stage/"licenses/crates"/prefix/path,data)
            require(count>0 and declared is not None,f"incomplete crate attribution {name}")
            crate_manifest.append({"name":name,"version":version,"crateSha256":p["checksum"],"license":declared,"noticeFiles":count})
        rust=Path.home()/".rustup/toolchains/nightly-2026-08-15-x86_64-unknown-linux-gnu/share/doc/rust"
        for name in ("COPYRIGHT-library.html","COPYRIGHT.html"):copy_file(rust/name,stage/"licenses/rust"/name)
        for f in sorted((rust/"licenses").iterdir()):
            if f.is_file() and not f.is_symlink():copy_file(f,stage/"licenses/rust/licenses"/f.name)
        require("musl libc" in (stage/"licenses/rust/COPYRIGHT-library.html").read_text(),"missing Rust musl attribution")
        for path,name in zip(lockpaths,("antt-Cargo.lock","image-Cargo.lock")):copy_file(path,stage/"provenance"/name)
        inventory=[{"path":p.relative_to(stage).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)}
                   for p in sorted(stage.rglob("*")) if p.is_file()]
        manifest={"product":"Rattle Studio VN engine","platform":"linux-x64","stage":"final","upstream":"https://github.com/anthropics/rattle",
                  "upstreamPin":PIN,"compilerSha256":RATTLE_SHA,"anttSha256":ANTT_SHA,"rustToolchain":"nightly-2026-08-15",
                  "bazelTested":"9.3.1","stage4Stage5ByteEqual":True,"positiveProofSeconds":935,"negativeProofSeconds":11,
                  "scope":"whole-library; compiler not certified","upstreamNoticeFiles":upstream_count,"registryCrates":crate_manifest,"files":inventory}
        write(stage/"manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2).encode()+b"\n")
        sums="".join(f'{v["sha256"]}  {v["path"]}\n' for v in inventory)+f"{sha(stage/'manifest.json')}  manifest.json\n"
        write(stage/"SHA256SUMS",sums.encode())
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as raw,gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0,compresslevel=6) as zipped,tarfile.open(fileobj=zipped,mode="w") as tar:
            for p in sorted(stage.rglob("*")):
                if not p.is_file():continue
                rel=p.relative_to(stage).as_posix(); info=tarfile.TarInfo(rel)
                info.size=p.stat().st_size;info.mtime=0;info.mode=0o755 if rel.startswith("bin/") or rel=="install-engine.sh" else 0o644
                with p.open("rb") as f:tar.addfile(info,f)
        expected={p.relative_to(stage).as_posix():sha(p) for p in stage.rglob("*") if p.is_file()}
        with tarfile.open(out,"r:gz") as tar:
            names=set()
            for m in tar:
                require(m.isfile() and m.name in expected and m.name not in names,"unexpected archive member")
                require(hashlib.file_digest(tar.extractfile(m),"sha256").hexdigest()==expected[m.name],"archive verification failed")
                names.add(m.name)
            require(names==set(expected),"archive file count mismatch")
        with side.open("x",encoding="ascii",newline="\n") as f:f.write(f"{sha(out)}  {out.name}\n")
        print(f"ENGINE ARCHIVE {out}\nSHA256 {sha(out)}\n{len(expected)} files; {upstream_count} upstream notices; {len(crate_manifest)} verified registry crates")
if __name__=="__main__":main()
