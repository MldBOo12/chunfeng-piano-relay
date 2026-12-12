#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
WORK="${RELAY_WORK_DIR:-work}"
PYTHON="${RELAY_PYTHON:-python}"
SOUNDFONT="${RELAY_SOUNDFONT:?Please set RELAY_SOUNDFONT to a local .sf2 file.}"
[[ -f "$SOUNDFONT" ]] || { echo "找不到音色库 $SOUNDFONT" >&2; exit 1; }
opening=()
prepare=()
if [[ -n "${RELAY_OPENING_AUDIO:-}" ]]; then
  [[ -f "$RELAY_OPENING_AUDIO" ]] || { echo '找不到片头录音。' >&2; exit 1; }
  opening+=("$RELAY_OPENING_AUDIO")
  prepare+=(--recording)
fi
"$PYTHON" "$ROOT/relay/prepare.py" --work "$WORK" "${prepare[@]}" "$@"
export RELAY_WORK_DIR="$WORK"
if [[ -z "${RELAY_STAGE:-}" ]]; then
  "$ROOT/render.sh" basic-stage
  RELAY_STAGE="$WORK/stage.mp4"
fi
"$ROOT/render.sh" final "$SOUNDFONT" "$RELAY_STAGE" "${opening[@]}"
printf '成片 %s/final.mp4\n封面 %s/cover.jpg\nMIDI %s/performance.mid\n' "$WORK" "$WORK" "$WORK"
