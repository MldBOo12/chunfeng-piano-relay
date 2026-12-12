#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
WORK=$(cd "${RELAY_WORK_DIR:-work}" && pwd)
export RELAY_WORK_DIR="$WORK" OPENBLAS_NUM_THREADS=1
PYTHON="${RELAY_PYTHON:-python}"
MODE="${1:-}"
TIMING="$WORK/public/timing.json"
if [[ "$MODE" == "basic-stage" ]]; then
  "$PYTHON" "$ROOT/relay/basic_stage.py" "$TIMING" |
    ffmpeg -nostdin -v error -y -f rawvideo -pix_fmt rgb24 -s 1080x1920 -framerate 60 -i - \
      -c:v libx264 -threads 2 -preset ultrafast -crf 16 -pix_fmt yuv420p "$WORK/stage.mp4"
  exit 0
fi
if [[ "$MODE" != final || $# -lt 3 || $# -gt 4 ]]; then
  echo 'Usage: ./render.sh basic-stage | ./render.sh final piano.sf2 stage.mp4 [opening-audio]' >&2
  exit 2
fi
SOUNDFONT="$2"
STAGE="$3"
RECORDING="${4:-}"
readarray -t config < <("$PYTHON" - "$TIMING" <<'PY'
import json,sys
with open(sys.argv[1]) as f: t=json.load(f)
print(round(t['duration']*60))
print(int(t.get('has_recording',False)))
print(t['switches'][0])
PY
)
if [[ ${config[1]} == 1 && -z "$RECORDING" || ${config[1]} == 0 && -n "$RECORDING" ]]; then
  echo 'Please match prepare.py --recording to the presence of opening audio.' >&2
  exit 2
fi
"$PYTHON" "$ROOT/relay/audio.py" --timing "$TIMING" --soundfont "$SOUNDFONT" --output "$WORK/piano.flac"
MIX="$WORK/piano.flac"
if [[ -n "$RECORDING" ]]; then
  fade=$("$PYTHON" -c 'import sys; print(max(0.,float(sys.argv[1])-.16))' "${config[2]}")
  cut=$("$PYTHON" -c 'import sys;print(float(sys.argv[1])+.09)' "${config[2]}")
  ffmpeg -nostdin -v error -y -i "$MIX" -i "$RECORDING" \
    -filter_complex "[1:a]aresample=48000,adelay=420:all=1,afade=t=out:st=$fade:d=0.25,atrim=end=$cut,volume=.72[a];[0:a][a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.95:level=0:latency=1" \
    -c:a flac "$WORK/mix.flac"
  MIX="$WORK/mix.flac"
fi
TEMP=$(mktemp "$WORK/.final-XXXXXXXX.mp4")
trap 'rm -f "$TEMP"' EXIT
"$PYTHON" "$ROOT/relay/composite.py" --stage "$STAGE" --stop "${config[0]}" --visual-v2 --beethoven-strike |
  ffmpeg -nostdin -v error -y -f rawvideo -pix_fmt bgra -s 1080x1920 -framerate 60 -i - \
    -i "$MIX" -map 0:v:0 -map 1:a:0 -vf 'scale=out_color_matrix=bt709:out_range=tv,setsar=1' \
    -filter_threads 1 -c:v libx264 -threads 2 -preset ultrafast -crf 15 -pix_fmt yuv420p \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
    -c:a aac -b:a 320k -ar 48000 -movflags +faststart "$TEMP"
mv "$TEMP" "$WORK/final.mp4"
