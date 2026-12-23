#!/bin/bash
# Archive the signed app before adding the DMG's /Applications shortcut.
set -euo pipefail
image=$1
archive=$2
[[ $archive = /* && ! -e $archive ]]
cd "$image"
cmp recomplauncher.json "Auto Modellista.app/Contents/Resources/recomplauncher.json"
test -x "Auto Modellista.app/Contents/MacOS/AutoModellista"
# Store framework links as links; dereferencing them changes the signed bundle.
zip -qry "$archive" "Auto Modellista.app" recomplauncher.json
