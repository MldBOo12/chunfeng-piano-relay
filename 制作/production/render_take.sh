#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export OPENBLAS_NUM_THREADS=1
frames=$(python -c 'import json; print(round(json.load(open("public/timing.json"))["duration"]*60))')
mode=${1:?Specify preview or final}
mix="${DAYLIGHT_MIX:-render/牵丝戏纯享曲-混音.flac}"
case "$mode" in
  preview)
    stage=render/notefall-take-handoff-preview.mp4
    output=render/牵丝戏纯享曲-交棒短样.mp4
    start=588
    stop=876
    source_frame=$((start-540))
    ;;
  final)
    stage="${ODE_STAGE_PATH:-render/notefall-revised-full.mp4}"
    output="${DAYLIGHT_FINAL:-render/牵丝戏纯享曲-成片.mp4}"
    start=0
    stop=$frames
    source_frame=0
    ;;
  *) exit 2 ;;
esac
sec=$(python -c "print($start/60)")
length=$(python -c "print(($stop-$start)/60)")
python production/composite_revision.py --visual-v2 --beethoven-strike --stage "$stage" \
  --source-frame "$source_frame" --start "$start" --stop "$stop" |
ffmpeg -nostdin -hide_banner -v warning -y -stats_period 20 -progress "render/take-${mode}-composite-progress.txt" \
  -f rawvideo -pixel_format bgra -video_size 1080x1920 -framerate 60 -i - \
  -ss "$sec" -t "$length" -i "$mix" -map 0:v:0 -map 1:a:0 \
  -vf 'scale=out_color_matrix=bt709:out_range=tv,setsar=1' -filter_threads 1 \
  -c:v libx264 -preset ultrafast -threads 2 -profile:v high -level:v 4.2 -pix_fmt yuv420p -g 120 \
  -b:v 11500k -minrate 11500k -maxrate 11500k -bufsize 23000k \
  -x264-params 'nal-hrd=cbr:force-cfr=1:8x8dct=1' \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
  -bsf:v 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1' \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart+write_colr \
  -metadata title='牵丝戏纯享曲 · 十位大师钢琴接力' "$output"
[[ $(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$output") == "$((stop-start))" ]]
if [[ "$mode" = final && -z "${DAYLIGHT_FINAL:-}" ]]; then
  mv "$output" '../交付/牵丝戏纯享曲-十位大师-1080x1920-60fps.mp4'
fi
