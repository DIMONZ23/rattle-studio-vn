#!/usr/bin/env bash
# Install only verified engine binaries into a clean pinned upstream checkout; no global state.
set -euo pipefail
pin=3237c1496bb7566637d2bacf51c67d8c984d4e56
compiler=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
antt=40a8837327537ea2c6ab5de2de92b5df1790169a48843c0b8b4e0515f44d6425
[[ $# == 1 && "$1" == /* ]] || { echo "Usage: install-engine.sh /absolute/pinned/upstream/checkout" >&2;exit 2; }
root=$(realpath -e "$1")
bundle=$(cd "$(dirname "$0")" && pwd -P)
[[ $(uname -m) == x86_64 ]] || { echo 'Requires x86-64 Linux' >&2;exit 2; }
grep -qw avx2 /proc/cpuinfo || { echo 'Requires AVX2' >&2;exit 2; }
test "$(git -C "$root" rev-parse --show-toplevel)" = "$root"
test "$(git -C "$root" rev-parse HEAD)" = "$pin"
test -z "$(git -C "$root" status --porcelain)"
test -f "$root/rattle/MODULE.bazel" && test ! -e "$root/rattle/user.bazelrc"
(cd "$bundle" && sha256sum --check --strict SHA256SUMS --status)
test "$(sha256sum "$bundle/bin/rattle"|cut -d' ' -f1)" = "$compiler"
test "$(sha256sum "$bundle/bin/antt"|cut -d' ' -f1)" = "$antt"
# Reject linked destinations and any mismatching existing file before copying either binary.
for dir in rattle rattle/build rattle/build/cargo rattle/build/cargo/release; do
  test ! -L "$root/$dir"
  if test -e "$root/$dir"; then test -d "$root/$dir"; fi
done
check_dest() {
  test ! -L "$1" || return 1
  if test -e "$1"; then
    test -f "$1" && test -x "$1" && test "$(sha256sum "$1"|cut -d' ' -f1)" = "$2"
  fi
}
r="$root/rattle/build/rattle"; a="$root/rattle/build/cargo/release/antt"
check_dest "$r" "$compiler" && check_dest "$a" "$antt" || { echo 'Refusing to overwrite an existing or linked engine binary; use a separate clean checkout.' >&2;exit 3; }
mkdir -p "$root/rattle/build/cargo/release"
if ! test -e "$r"; then cp --no-clobber --preserve=mode "$bundle/bin/rattle" "$r"; fi
if ! test -e "$a"; then cp --no-clobber --preserve=mode "$bundle/bin/antt" "$a"; fi
check_dest "$r" "$compiler" && check_dest "$a" "$antt"
test -z "$(git -C "$root" status --porcelain)"
sha256sum "$r" "$a"
echo 'Verified engine installed in pinned checkout. No SDK, Bash, WSL, Bazel or PATH changes.'
