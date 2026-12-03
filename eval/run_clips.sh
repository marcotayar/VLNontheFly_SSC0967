#!/usr/bin/env bash
# 4B INT4 on every frame of the three clips, GPU 1 only (GPU 0 left free), then render.
set -u
cd "$(dirname "$0")/.."
r4=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
clip() {
  local gpu="$1" name="$2" d="data/waypoint-eval/clips/$2"
  [[ -e "$d/4b-int4.jsonl" ]] || VLN_GPUS="device=$gpu" ./ablation/run.sh --manifest "$d/manifest.jsonl" \
    --output "$d/4b-int4.jsonl" --model Qwen/Qwen3.5-4B --revision "$r4" --precision int4 --warmup 1 --repeats 1 > "$d/4b-int4.log" 2>&1
  python3 eval/render_clip_video.py "$name" 4b-int4
}
clip 1 diner-seat; clip 1 house-fridge; clip 1 house-bed
for c in diner-seat house-fridge house-bed; do python3 eval/render_clip_video.py "$c" oracle; done
printf "file 'clips/%s/4b-int4.mp4'\n" diner-seat house-fridge house-bed > data/waypoint-eval/concat.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i data/waypoint-eval/concat.txt -c copy data/waypoint-eval/waypoint-videos-4b-int4.mp4
# Tommaselli's pruning row on the model that works: 4B prune 20%/50% (after the clips, so timings are not shared)
eval/run_4b_pruning.sh
python3 eval/waypoint_metrics.py && python3 eval/plot_waypoints.py
