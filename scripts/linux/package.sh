#!/usr/bin/env bash
# Only repository inputs and a checksum-pinned AppImage runtime enter the package.
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -sm) == 'Linux x86_64' && $1 =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
version=$1
mkdir -p "$2"
out=$(realpath "$2")
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
app="$stage/AutoModellista"
mkdir -p "$app/source"
git archive HEAD -- LICENSE scripts/{disc,modules}.py scripts/fetch_{wgpu,lib}.sh \
    scripts/linux/{Containerfile,live-compiler.sh} | tar -xf - -C "$app/source"
cp am.py "$app/source/"
cp scripts/{ps2nr_sdk,warmup}.py "$app/source/scripts/"
python3 scripts/ps2nr_sdk.py "$app/source/ps2nr-sdk.zip"
install -m 755 scripts/desktop.py "$app/AppRun"
cp recomplauncher.json scripts/linux/AutoModellista.desktop "$app/"
cp store-art/icon.png "$app/AutoModellista.png"
cp store-art/icon.png "$app/.DirIcon"
echo "$version" > "$app/VERSION"
test -x "$app/source/scripts/linux/live-compiler.sh"
prefix="AutoModellista-v$version-Linux-x64"
tar -czf "$out/$prefix.tar.gz" -C "$stage" AutoModellista
curl -fsSL --retry 4 -o "$stage/runtime" \
    https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
echo "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  $stage/runtime" | sha256sum -c -
mksquashfs "$app" "$stage/fs" -noappend -all-root -comp gzip -no-progress -processors 2
image="$out/$prefix.AppImage"
cat "$stage/runtime" "$stage/fs" > "$image"
chmod 755 "$image"
(
    cd "$stage"
    "$image" --appimage-extract >/dev/null
    diff -qr AutoModellista squashfs-root
    [[ $(APPIMAGE_EXTRACT_AND_RUN=1 "$image" --version) == "Auto Modellista $version" ]]
)
