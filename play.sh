#!/usr/bin/env bash
# Native non-Steam shortcut. The Python parent holds the session lock until exit.
set -euo pipefail
root="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export SDL_JOYSTICK_HIDAPI="${SDL_JOYSTICK_HIDAPI:-0}"
export SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS="${SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS:-1}"
unset LD_PRELOAD
exec python3 -B "$root/am.py" play --steam "$@"
