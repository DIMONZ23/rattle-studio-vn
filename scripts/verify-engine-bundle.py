#!/usr/bin/env python3
"""Independently verify the immutable engine archive, then emit a safe Windows package reference."""
import hashlib,json,sys,tarfile
from pathlib import Path,PurePosixPath
PIN="3237c1496bb7566637d2bacf51c67d8c984d4e56"
RATTLE="f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
ANTT="40a8837327537ea2c6ab5de2de92b5df1790169a48843c0b8b4e0515f44d6425"
def require(ok,message):
    if not ok:raise RuntimeError(message)
def main():
    archive=Path(sys.argv[1]).resolve(strict=True)
    with archive.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    require(Path(str(archive)+".sha256").read_text(encoding="ascii").split()==[digest,archive.name],"archive sidecar mismatch")
    observed={};manifest_raw=None;sums=None
    with tarfile.open(archive,"r:gz") as tar:
        for m in tar:
            rel=PurePosixPath(m.name)
            require(m.isfile() and not rel.is_absolute() and rel.as_posix()==m.name and all(x not in ("",".","..") and "\n" not in x and "\r" not in x and "\\" not in x for x in rel.parts),"unsafe engine archive member")
            require(m.name not in observed and 0<=m.size<=200_000_000 and len(observed)<5000,"unexpected member or size")
            with tar.extractfile(m) as f:
                if m.name in ("manifest.json","SHA256SUMS"):
                    require(m.size<2_000_000,"metadata too large")
                    data=f.read()
                    if m.name=="manifest.json":manifest_raw=data
                    else:sums=data
                    value=hashlib.sha256(data).hexdigest()
                else:value=hashlib.file_digest(f,"sha256").hexdigest()
            observed[m.name]=(m.size,value)
    require(manifest_raw is not None and sums is not None,"missing engine manifest")
    manifest=json.loads(manifest_raw)
    require(manifest.get("upstreamPin")==PIN and manifest.get("stage")=="final" and manifest.get("platform")=="linux-x64" and manifest.get("stage4Stage5ByteEqual") is True and manifest.get("compilerSha256")==RATTLE and manifest.get("anttSha256")==ANTT,"engine identity mismatch")
    expected={v["path"]:(v["bytes"],v["sha256"]) for v in manifest["files"]}
    require(len(expected)==len(manifest["files"]) and not {"manifest.json","SHA256SUMS"}.intersection(expected),"duplicate/metadata paths")
    require(set(observed)==set(expected)|{"manifest.json","SHA256SUMS"},"archive inventory mismatch")
    require(all(observed[k]==value for k,value in expected.items()),"engine file hash mismatch")
    require(expected.get("bin/rattle",(0,""))[1]==RATTLE and expected.get("bin/antt",(0,""))[1]==ANTT,"engine executable hash mismatch")
    require(all(k in expected for k in ("install-engine.sh","ENGINE-README.md","licenses/upstream/LICENSE","licenses/upstream/NOTICE","licenses/upstream/rattle/NOTICE","licenses/upstream/antt/NOTICE.md","licenses/rust/COPYRIGHT-library.html")),"required attribution/installer missing")
    expected_sums="".join(f'{v["sha256"]}  {v["path"]}\n' for v in manifest["files"])+f'{hashlib.sha256(manifest_raw).hexdigest()}  manifest.json\n'
    require(sums==expected_sums.encode(),"engine checksum list mismatch")
    print(json.dumps({"fileName":archive.name,"sha256":digest,"platform":"linux-x64","upstreamPin":PIN,"compilerSha256":RATTLE,"anttSha256":ANTT,"stage":"final"}))
if __name__=="__main__":main()
