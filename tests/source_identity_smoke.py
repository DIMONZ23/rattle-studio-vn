"""The embedded proof and implementation fixture bytes must not depend on checkout EOL policy."""
import hashlib, subprocess, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES=[
    "tests/fixtures/correctness-good/src/lib.rt",
    "tests/fixtures/correctness-good/proofs/Lib.antt",
    "tests/fixtures/loop-good/src/lib.rt",
    "tests/fixtures/loop-good/proofs/Lib.antt",
    "tests/fixtures/loop-good/proofs/Invariants.antt",
    "tests/fixtures/conformance-good/implementation.mjs",
    "tests/fixtures/conformance-good/implementation.py",
    "tests/fixtures/conformance-good/implementation.cs",
    "src/RattleStudio.Core/FiniteConformanceEngine.cs",
    "tests/fixtures/euclidean-good/src/lib.rt",
    "tests/fixtures/euclidean-good/proofs/Lib.antt",
    "tests/fixtures/euclidean-good/implementation.mjs",
    "tests/fixtures/euclidean-good/implementation.py",
    "tests/fixtures/euclidean-good/implementation.cs",
    "tests/fixtures/interval-good/src/lib.rt",
    "tests/fixtures/interval-good/proofs/Lib.antt",
    "tests/fixtures/interval-good/implementation.mjs",
    "tests/fixtures/interval-good/implementation.py",
    "tests/fixtures/interval-good/implementation.cs",
]
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
passed=0
def check(label,condition):
    global passed
    if not condition: raise AssertionError(label)
    passed+=1
    print("PASS",label,flush=True)
expected={path:git("show",":"+path) for path in FILES}
for path,blob in expected.items():
    check("exact indexed LF bytes "+path, b"\r" not in blob and blob==(ROOT/path).read_bytes())
for autocrlf in ("true","false"):
    with tempfile.TemporaryDirectory(prefix="rattle-checkout-") as temp:
        # Export only the tracked files to a new directory, not an existing workspace.
        prefix=Path(temp).as_posix()+"/"
        git("-c","core.autocrlf="+autocrlf,"checkout-index","--prefix="+prefix,"--",*FILES)
        for path,blob in expected.items():
            check("checkout autocrlf="+autocrlf+" "+path, (Path(temp)/path).read_bytes()==blob)
for path,blob in expected.items():
    print("SOURCE_SHA",path,hashlib.sha256(blob).hexdigest(),flush=True)
print(f"SOURCE IDENTITY TOTAL {passed} PASS {passed} FAIL 0",flush=True)
