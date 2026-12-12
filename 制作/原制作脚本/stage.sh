#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
port=${1:-4196}
export RELAY_VITE_CACHE="$PWD/render/vite-cache"
export SACRED_STAGE_URL="http://127.0.0.1:$port/sacred-stage.html"
export SACRED_ANGLE=gl-egl
export SACRED_OZONE=headless
export SACRED_FAST=1
export SACRED_KEY_LIGHT_TEST=off
export ODE_STAGE_PATH="$PWD/render/notefall-native.mp4"
(
  cd notefall
  node node_modules/vite/bin/vite.js --host 127.0.0.1 --port "$port" --strictPort
) > render/vite.log 2>&1 &
vite=$!
trap 'kill "$vite" 2>/dev/null || true' EXIT
for i in {1..60}; do
  if curl -fsS "$SACRED_STAGE_URL" >/dev/null 2>&1; then break; fi
  sleep .5
done
duration=$(python -c 'import json; print(json.load(open("public/timing.json"))["duration"])')
if [[ "${2:-}" = proof ]]; then
  ODE_STAGE_PATH="$PWD/render/notefall-proof.mp4" python checks/notefall-revision.py export 0 6 1080 1920 sample
else
  python checks/notefall-revision.py export 0 "$duration" 1080 1920 revised-full
fi
