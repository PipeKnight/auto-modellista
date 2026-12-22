#!/bin/bash
# Exercise the exact executable Finder starts, with no disc or user profile.
set -euo pipefail
app=$(cd "$1" && pwd -P)
exe="$app/Contents/MacOS/AutoModellista"
export AM_WORK_DIR="$2/Local Data [test]"
mkdir -p "$AM_WORK_DIR"
unset CMAKE_PREFIX_PATH DYLD_LIBRARY_PATH DYLD_FRAMEWORK_PATH
lipo "$exe" -verify_arch arm64
codesign --verify --deep --strict "$app"
"$exe" --version
"$exe" --help | grep 'inspect'
dd if=/dev/zero of="$AM_WORK_DIR/bad disc.iso" bs=2048 count=32 2>/dev/null
if "$exe" inspect "$AM_WORK_DIR/bad disc.iso" >"$AM_WORK_DIR/inspect.log" 2>&1; then
    echo "Accepted an invalid disc" >&2
    exit 1
fi
grep 'no primary volume descriptor' "$AM_WORK_DIR/inspect.log"
"$exe" check
runner=( "$AM_WORK_DIR"/fixture-*/build/ps2run )
[[ ${#runner[@]} == 1 && -x "$runner" ]]
lipo "$runner" -verify_arch arm64
otool -L "$runner" | grep 'SDL2.framework'
if otool -L "$runner" | grep -E '/opt/homebrew/|/usr/local/'; then exit 1; fi
if "$runner" >"$AM_WORK_DIR/usage.log" 2>&1; then exit 1; fi
grep 'usage: ps2run' "$AM_WORK_DIR/usage.log"
codesign --verify --deep --strict "$app"
test ! -e "$app/Contents/Resources/source/local"
echo "PASS packaged launcher, invalid disc, local arm64 preparation, SDL, runner and bundle integrity"
