#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
UPSTREAM=$(cd "${1:?Path to your Notefall source checkout}" && pwd)
WORK=$(cd "${2:-work}" && pwd)
[[ -f "$UPSTREAM/src/export/renderVideo.ts" && -d "$UPSTREAM/public" ]]
cp "$HERE/sacred-stage.html" "$UPSTREAM/relay-sacred-stage.html"
cp "$HERE/sacred-stage.tsx" "$UPSTREAM/src/relay-stage.tsx"
cp "$WORK/public/timing.json" "$UPSTREAM/public/relay-timing.json"
cp "$WORK/public/secret-room.jpg" "$UPSTREAM/public/relay-room.jpg"
