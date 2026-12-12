#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p ../交付
export OPENBLAS_NUM_THREADS=1
readarray -t take < <(python -c 'import json; x=json.load(open("public/timing.json"));print(x["title"]);print(round(x["duration"]*60))')
stage="$PWD/render/notefall-native.mp4"
frames="${take[1]}"
title="${take[0]}"
out="$PWD/../交付/$title-十位大师-1080x1920-60fps.mp4"
got=$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$stage")
if ((got<frames)); then
  echo "Notefall rendered $got frames, expected at least $frames."
  exit 1
fi
python production/composite_revision.py --visual-v2 --beethoven-strike --stage "$stage" --start 0 --stop "$frames" |
ffmpeg -nostdin -hide_banner -v warning -y -stats_period 20 -progress "render/composite-progress.txt"   -f rawvideo -pixel_format bgra -video_size 1080x1920 -framerate 60 -i -   -i render/mix.flac -map 0:v:0 -map 1:a:0 -vf 'scale=out_color_matrix=bt709:out_range=tv,setsar=1'   -filter_threads 1 -c:v libx264 -preset ultrafast -threads 2 -profile:v high -level:v 4.2 -pix_fmt yuv420p -g 120   -crf 15 -maxrate 16100k -bufsize 32200k -x264-params 'force-cfr=1:8x8dct=1'   -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv   -c:a aac -b:a 320k -ar 48000 -movflags +faststart+write_colr   -metadata title="$title · 十位大师钢琴接力" "$out"
ffprobe -v error -show_streams -show_format -of json "$out" > render/delivery-technical.json
python - "$out" "$frames" <<'PY'
from pathlib import Path
import json,sys
f=Path(sys.argv[1])
streams=json.loads(Path("render/delivery-technical.json").read_text())["streams"]
v,a=streams[:2]
assert (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))==(1080,1920,'60/1',int(sys.argv[2])),v
assert a['codec_name']=='aac' and abs(float(a['duration'])-float(v['duration']))<.030,a
print(f.name,f.stat().st_size,'bytes,',v['duration'],'seconds')
PY
