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
runner=( "$AM_WORK_DIR"/fixture-*/build-*/ps2run )
[[ ${#runner[@]} == 1 && -x "$runner" ]]
lipo "$runner" -verify_arch arm64
otool -L "$runner" | grep 'SDL2.framework'
if otool -L "$runner" | grep -E '/opt/homebrew/|/usr/local/'; then exit 1; fi
if "$runner" >"$AM_WORK_DIR/usage.log" 2>&1; then exit 1; fi
grep 'usage: ps2run' "$AM_WORK_DIR/usage.log"
python3 -B tests/synthetic_disc.py "$AM_WORK_DIR"
"$exe" prepare "$AM_WORK_DIR/test disc.iso" | grep -F '[setup] EE drained, VU drained'
"$exe" prepare "$AM_WORK_DIR/test disc.iso" | grep -F '[setup] Verified warm cache'
for type in iso zip; do
    log="$AM_WORK_DIR/play-$type.log"
    PS2_GS=software "$exe" play "$AM_WORK_DIR/test disc.$type" --headless -- --frames 3 >"$log" 2>&1 || {
        tail -40 "$log"; exit 1;
    }
    grep 'SLES_511.91: layout=generic' "$log"
    grep 'stopped after 3 frames, .*frame limit reached' "$log"
    game=( "$AM_WORK_DIR"/SLES_511.91-*/build-*/ps2run )
    [[ ${#game[@]} == 1 && -x "${game[0]}" ]]
    identity=$(stat -f '%i:%m' "${game[0]}")
    if [[ $type == iso ]]; then original=$identity; else [[ $original == "$identity" ]]; fi
done
cmp "$AM_WORK_DIR/test disc.iso" "$AM_WORK_DIR"/images/*.iso
# Use Launch Services, the bundled SDL framework and a real Cocoa window.
# Hosted macOS machines need not expose an accelerated Metal device.
window="$AM_WORK_DIR/window.log"
open -n -W --env "AM_WORK_DIR=$AM_WORK_DIR" --env PS2_GS=software --env PS2_SDL_RENDERER=1 \
    --env SDL_AUDIODRIVER=dummy --env SDL_RENDER_DRIVER=software \
    --stderr "$window" --stdout "$AM_WORK_DIR/window-build.log" "$app" \
    --args play "$AM_WORK_DIR/test disc.iso" -- --no-record --frames 3
grep -F '[window] presenting through SDL' "$window" || {
    tail -30 "$AM_WORK_DIR/window-build.log" "$window"; exit 1;
}
grep 'stopped after 3 frames, .*frame limit reached' "$window"
# A software Cocoa window does not verify the Metal layer. Test it when
# the host exposes a device; a failed probe is not a reason to skip.
devices=$(xcrun swift -e 'import Metal; print(MTLCopyAllDevices().count)')
if [[ $devices == 0 ]]; then
    echo "SKIP Metal: MTLCopyAllDevices returned no devices"
else
    [[ $devices =~ ^[1-9][0-9]*$ ]]
    metal="$AM_WORK_DIR/metal.log"
    open -n -W --env "AM_WORK_DIR=$AM_WORK_DIR" --env PS2_GS=gpu \
        --env SDL_AUDIODRIVER=dummy --stderr "$metal" --stdout "$AM_WORK_DIR/metal-build.log" "$app" \
        --args play "$AM_WORK_DIR/test disc.iso" --windowed --scale 1 -- --no-record --frames 3
    grep -E '^\[gpu\] .* on Metal$' "$metal"
    grep -F '[window] presenting through WebGPU' "$metal"
    grep -F 'stopped after 3 frames, 17694726 cycles: frame limit reached' "$metal"
    grep -F '[window] closed' "$metal"
    echo "PASS synthetic Metal launch ($devices devices)"
    build=$(dirname "${runner[0]}")
    cmake --build "$build" --parallel "${AM_JOBS:-3}" --target am-display-readback am-scale-switch
    for scale in 1 3 4; do
        PS2_GS=gpu PS2_SCALE=$scale PS2_GPU_SUBMIT_THREAD=1 "$build/am-display-readback"
    done
    for fault in '' boot:allocation boot:bindings boot:shader live:allocation live:bindings live:shader; do
        PS2_GS=gpu PS2_SCALE=2 PS2_AUTO_SCALE=1 PS2_GPU_SUBMIT_THREAD=1 \
            PS2_TEST_SCALE_FAIL="$fault" "$build/am-scale-switch"
    done
fi
codesign --verify --deep --strict "$app"
test ! -e "$app/Contents/Resources/source/local"
echo "PASS packaged launcher, invalid disc, local arm64 preparation, SDL, ISO/ZIP boot, runner reuse and bundle integrity"
