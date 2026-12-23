#!/usr/bin/env bash
set -euo pipefail
# Both EE and VU submit absolute paths beneath the current disc's cache.
cache="${AM_LIVE_CACHE:?missing translation cache}"
exec podman run --rm --pull=never --network=none --userns=keep-id \
    --security-opt label=disable -v "$cache/ee:$cache/ee:rw" -v "$cache/vu:$cache/vu:rw" -w "$cache" \
    "${AM_BUILDER_IMAGE:?missing builder image}" /usr/bin/clang++-18 "$@"
