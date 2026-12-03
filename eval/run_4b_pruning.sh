#!/usr/bin/env bash
# Pruning on 4B (Tommaselli's pruning row on the model that works); same settings as run_all.sh.
set -u
cd "$(dirname "$0")/.."
out="ablation/results/study-waypoints"
r4=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
run() {
  local gpu="$1" name="$2" fraction="$3"
  [[ -e "$out/$name.jsonl" ]] && return
  echo "START $name gpu$gpu $(date -u +%FT%TZ)" >> "$out/status.log"
  if VLN_GPUS="device=$gpu" ./ablation/run.sh --manifest data/tartanair/pilot/manifest.jsonl --output "$out/$name.jsonl" \
     --model Qwen/Qwen3.5-4B --revision "$r4" --precision fp16 --prune-fraction "$fraction" --warmup 1 --repeats 1 > "$out/$name.log" 2>&1
  then echo "PASS $name $(date -u +%FT%TZ)" >> "$out/status.log"; else echo "FAIL $name $(date -u +%FT%TZ)" >> "$out/status.log"; fi
}
run 1 4b-prune20 0.2; run 1 4b-prune50 0.5  # GPU 1 only, GPU 0 left free
