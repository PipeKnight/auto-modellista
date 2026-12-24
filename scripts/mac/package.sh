#!/bin/bash
# Build the read-only, game-free Apple Silicon bundle from the current commit.
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -sm) == 'Darwin arm64' ]]
version=${1:-0.1.0}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
out="${2:-$PWD/local/mac}"
mkdir -p "$out"
out=$(cd "$out" && pwd -P)
target="$out/Auto Modellista.app"
[[ ! -e "$target" ]] || { echo "Output already exists: $target" >&2; exit 1; }
stage=$(mktemp -d "$out/.package.XXXXXX")
mounted=false
cleanup() {
    if $mounted; then hdiutil detach -quiet "$stage/mount" || return; fi
    rm -rf "$stage"
}
trap cleanup EXIT
app="$stage/Auto Modellista.app"
contents="$app/Contents"
res="$contents/Resources"
mkdir -p "$contents/MacOS" "$contents/Frameworks" "$res/source" "$stage/mount"
git archive HEAD -- CMakeLists.txt am.py LICENSE ally cmake host recomp runtime scripts/disc.py scripts/warmup.py scripts/desktop.py \
    'tests/*.cpp' | tar -xf - -C "$res/source"
cp recomplauncher.json "$res/"
cp store-art/icon.icns "$res/AppIcon.icns"
iconutil -c iconset -o "$stage/AppIcon.iconset" "$res/AppIcon.icns"  # fails if macOS cannot read the icon
if [[ ! -f local/darwin/third_party/wgpu-native/lib/libwgpu_native.a ]]; then
    AM_DEPS=local/darwin/third_party bash scripts/fetch_wgpu.sh
fi
gpu=local/darwin/third_party/wgpu-native
mkdir -p "$res/wgpu-native/lib"
cp -R "$gpu/include" "$res/wgpu-native/"
cp "$gpu/lib/libwgpu_native.a" "$res/wgpu-native/lib/"
curl -fsSL --retry 4 -o "$stage/sdl.dmg" \
    https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10.dmg
echo "4a7ac31640d70214e848f994be8a12849c0f97918a7e6c2e27a40036166d1a7f  $stage/sdl.dmg" | shasum -a 256 -c -
hdiutil attach -quiet -readonly -nobrowse -mountpoint "$stage/mount" "$stage/sdl.dmg"
mounted=true
framework="$contents/Frameworks/SDL2.framework"
ditto "$stage/mount/SDL2.framework" "$framework"
hdiutil detach -quiet "$stage/mount"
mounted=false
lipo "$framework/SDL2" -verify_arch arm64
test -f "$framework/Headers/SDL.h"
codesign --force --sign - "$framework"
xcrun clang -Os -arch arm64 -mmacosx-version-min=15.0 -fobjc-arc -framework Cocoa -framework UniformTypeIdentifiers \
    scripts/mac/Launcher.m -o "$contents/MacOS/AutoModellista"
python3 - "$contents/Info.plist" "$version" <<'PY'
import plistlib, sys
with open(sys.argv[1], 'wb') as out:
    plistlib.dump(dict(CFBundleName="Auto Modellista", CFBundleDisplayName="Auto Modellista",
                       CFBundleIdentifier="io.github.pipeknight.auto-modellista",
                       CFBundleExecutable="AutoModellista", CFBundleIconFile="AppIcon", CFBundlePackageType="APPL",
                       CFBundleShortVersionString=sys.argv[2], CFBundleVersion=sys.argv[2],
                       LSMinimumSystemVersion="15.0", NSHighResolutionCapable=True), out)
PY
plutil -lint "$contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
mv "$app" "$target"
echo "$target"
