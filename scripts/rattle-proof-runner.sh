#!/usr/bin/env bash
# Trusted Studio runner for one controlled, fully checked Rattle library.
set -euo pipefail
export LC_ALL=C
pin=3237c1496bb7566637d2bacf51c67d8c984d4e56
mode=${1:-}
root=${2:-}
bazel=${3:-}
expected=${4:-}
stage=${5:-}
cache=${6:-}
if [[ "$cache" == "-" ]]; then cache=""; fi
if [[ "$root" != /* || "$bazel" != /* || ! "$expected" =~ ^[0-9a-fA-F]{64}$ || ! "$stage" =~ ^(stage2|final)$ ]]; then
  echo "Invalid trusted compiler configuration" >&2; exit 2
fi
root=$(realpath "$root")
test -f "$root/MODULE.bazel" && test -x "$root/build/rattle" && test -x "$bazel"
test "$(git -C "$root" rev-parse HEAD)" = "$pin"
test -z "$(git -C "$root" status --porcelain)"
test ! -e "$root/user.bazelrc"
actual=$(sha256sum "$root/build/rattle" | cut -d' ' -f1)
test "$actual" = "${expected,,}"
if [[ "$stage" == stage2 && -e "$root/build/stage2/rattle" ]]; then
  test "$(sha256sum "$root/build/stage2/rattle" | cut -d' ' -f1)" = "$actual"
fi
if [[ "$stage" == final ]]; then
  test "$actual" = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
fi
if [[ "$stage" == final && -e "$root/build/stage5/rattle" ]]; then
  test "$(sha256sum "$root/build/stage5/rattle" | cut -d' ' -f1)" = "$actual"
fi
if [[ "$mode" == probe ]]; then
  python3 - "$actual" "$stage" "$pin" <<'PROBE'
import json,sys
print("RATTLE_PROBE "+json.dumps(dict(compilerSha=sys.argv[1],stage=sys.argv[2],upstreamPin=sys.argv[3])))
PROBE
  exit 0
fi
test "$mode" = check
input=${7:-}
source_hash=${8:-}
limit=${9:-1800}
[[ "$input" == /* && "$source_hash" =~ ^[a-f0-9]{64}$ && "$limit" =~ ^[0-9]+$ ]] || exit 2
(( limit >= 60 && limit <= 7200 )) || exit 2
test -f "$input/src/lib.rt" && test -f "$input/source.sha256"
test "$(sha256sum "$input/source.sha256" | cut -d' ' -f1)" = "$source_hash"
test -z "$(find "$input" -type l -print -quit)"
[[ -z "$cache" || "$cache" == /* ]] || exit 2
cache=${cache:-"$HOME/.cache/rattle-studio-proof"}
jobs="$root/build/studio-proof-jobs"
mkdir -p "$jobs" "$cache"
test ! -L "$jobs"
exec 9>"$jobs/runner.lock"
if ! flock -n 9; then
  echo "RATTLE_PROOF_RECORD {\"kind\":\"busy\"}"
  exit 4
fi
job=$(mktemp -d "$jobs/job_XXXXXXXX")
for folder in src specs proofs lemmas; do
  if [[ -d "$input/$folder" ]]; then cp -a "$input/$folder" "$job/$folder"; fi
done
cp "$input/source.sha256" "$job/source.sha256"
(cd "$job" && sha256sum --check --status source.sha256)
# No user-supplied BUILD, module, unproved/sliced/axiom flags or arbitrary commands.
cat > "$job/BUILD.bazel" <<'BUILD'
load("//bazel:rules.bzl", "rattle_library")
rattle_library(name="studio_lib", proved=True, proves_on_build=True, threads=2)
BUILD
target="//${job#"$root/"}:studio_lib"
cd "$root"
set +e
systemd-run --user --scope --unit="rattle-studio-proof-${job##*/}" -p MemoryHigh=8G -p MemoryMax=9G -p MemorySwapMax=1G -p CPUQuota=250% \
  timeout --kill-after=30s "${limit}s" nice -n 15 "$bazel" --batch --nohome_rc --nosystem_rc --output_user_root="$cache" --host_jvm_args=-Xmx1024m \
  build --jobs=2 --local_resources=cpu=2 --local_resources=memory=6000 --define checked=off \
  --remote_cache= --remote_executor= --disk_cache= --verbose_failures --color=no --curses=no "$target" > "$job/proof.log" 2>&1
rc=$?
set -e
theorem="$root/bazel-bin/${job#"$root/"}/studio_lib.theorem"
typing="$root/bazel-bin/${job#"$root/"}/studio_lib.typing"
theorem_sha=""
typing_sha=""
kind=failed
if [[ "$rc" -eq 0 && -s "$theorem" && -s "$typing" ]]; then
  theorem_sha=$(sha256sum "$theorem" | cut -d' ' -f1)
  typing_sha=$(sha256sum "$typing" | cut -d' ' -f1)
  kind=checked
elif [[ "$rc" -eq 0 ]]; then
  kind=missing-artifacts
elif [[ "$rc" -eq 124 ]]; then
  kind=timeout
fi
tail -c 20000 "$job/proof.log" >&2
python3 - "$kind" "$actual" "$stage" "$source_hash" "$target" "$theorem_sha" "$typing_sha" "$job/proof.log" "$rc" <<'RESULT'
import json,sys
k,compiler,stage,source,target,theorem,typing,log,code=sys.argv[1:]
print("RATTLE_PROOF_RECORD "+json.dumps(dict(kind=k,compilerSha=compiler,stage=stage,sourceSha=source,target=target,theoremSha=theorem,typingSha=typing,logPath=log,buildExit=int(code),scope="whole-library",checkedMode="off")))
RESULT
exit "$rc"
