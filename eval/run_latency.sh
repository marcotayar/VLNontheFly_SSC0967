#!/usr/bin/env bash
# Controlled latency: every configuration back to back on GPU 1 only, same 12 cases, 1 warmup + 1 repeat.
# The 67-case runs measured accuracy; their timings overlapped other jobs on a shared machine.
set -u
cd "$(dirname "$0")/.."
out="ablation/results/study-waypoints/latency"
r2=15852e8c16360a2fea060d615a32b45270f8a8fc
r4=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
mkdir -p "$out"
# Fixed subset: every 6th pilot case (12 cases), image paths relative to the subset manifest.
[[ -e "$out/manifest.jsonl" ]] || python3 -c "
import json
rows = [json.loads(l) for l in open('data/tartanair/pilot/manifest.jsonl')][::6][:12]
for r in rows: r['image'] = '../../../../data/tartanair/pilot/' + r['image']
open('$out/manifest.jsonl', 'w').writelines(json.dumps(r) + '\\n' for r in rows)"
run() {
  local name="$1" model="$2" revision="$3" precision="$4" pruning="$5"
  [[ -e "$out/$name.jsonl" ]] && return
  echo "START $name $(date -u +%FT%TZ) load $(cut -d' ' -f1 /proc/loadavg)" >> "$out/status.log"
  VLN_GPUS="device=1" ./ablation/run.sh --manifest "$out/manifest.jsonl" --output "$out/$name.jsonl" --model "$model" \
    --revision "$revision" --precision "$precision" --prune-fraction "$pruning" --warmup 1 --repeats 1 > "$out/$name.log" 2>&1
  echo "END $name $? $(date -u +%FT%TZ) load $(cut -d' ' -f1 /proc/loadavg)" >> "$out/status.log"
}
run 2b-fp16 Qwen/Qwen3.5-2B "$r2" fp16 0
run 2b-int8 Qwen/Qwen3.5-2B "$r2" int8 0
run 2b-int4 Qwen/Qwen3.5-2B "$r2" int4 0
run 2b-prune20 Qwen/Qwen3.5-2B "$r2" fp16 0.2
run 2b-prune50 Qwen/Qwen3.5-2B "$r2" fp16 0.5
run 4b-fp16 Qwen/Qwen3.5-4B "$r4" fp16 0
run 4b-int8 Qwen/Qwen3.5-4B "$r4" int8 0
run 4b-int4 Qwen/Qwen3.5-4B "$r4" int4 0
run 4b-prune20 Qwen/Qwen3.5-4B "$r4" fp16 0.2
run 4b-prune50 Qwen/Qwen3.5-4B "$r4" fp16 0.5
