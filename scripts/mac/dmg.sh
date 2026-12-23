#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -sm) == 'Darwin arm64' && $1 =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
version=$1
mkdir -p "$2"
out=$(cd "$2" && pwd -P)
stage=$(mktemp -d)
mounted=false
cleanup() {
    if $mounted; then hdiutil detach "$stage/mount" || return; fi
    rm -rf "$stage"
}
trap cleanup EXIT
bash scripts/mac/package.sh "$version" "$stage/image"
cp recomplauncher.json "$stage/image/"
archive="$out/AutoModellista-v$version-macOS-arm64.zip"
bash scripts/mac/launcher-zip.sh "$stage/image" "$archive"
ditto -x -k "$archive" "$stage/unpacked"
diff -qr "$stage/image" "$stage/unpacked"
unpacked="$stage/unpacked/Auto Modellista.app"
codesign --verify --deep --strict "$unpacked"
python3 -B tests/package_entry.py "$unpacked" --version "$version" --parent "$stage"
codesign --verify --deep --strict "$unpacked"

ln -s /Applications "$stage/image/Applications"
image="$out/AutoModellista-v$version-macOS-arm64.dmg"
hdiutil create -volname 'Auto Modellista' -format UDZO -fs HFS+ -srcfolder "$stage/image" "$image"
hdiutil verify "$image"
mkdir "$stage/mount"
hdiutil attach -readonly -nobrowse -mountpoint "$stage/mount" "$image"
mounted=true
app="$stage/mount/Auto Modellista.app"
cmp recomplauncher.json "$stage/mount/recomplauncher.json"
diff -qr "$stage/image/Auto Modellista.app" "$app"
bash scripts/mac/check.sh "$app" "$stage"
python3 -B tests/package_entry.py "$app" --version "$version" --parent "$stage"
codesign --verify --deep --strict "$app"
