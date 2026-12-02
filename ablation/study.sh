#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
manifest="data/combined/pilot/manifest.jsonl"
out="${VLN_STUDY_DIR:-ablation/results/study-20261201}"
mkdir -p "$out"
run_variant() {
  local name="$1" model="$2" revision="$3" precision="$4" pruning="$5"
  echo "START $name $(date -u +%FT%TZ)" | tee -a "$out/status.log"
  if [[ -e "$out/$name.jsonl" ]]; then echo "SKIP $name output exists" | tee -a "$out/status.log"; return; fi
  if ./ablation/run.sh --manifest "$manifest" --output "$out/$name.jsonl" --model "$model" --revision "$revision" --precision "$precision" --prune-fraction "$pruning" --warmup 1 --repeats 1 > "$out/$name.log" 2>&1; then
    echo "PASS $name $(date -u +%FT%TZ)" | tee -a "$out/status.log"
  else
    echo "FAIL $name $(date -u +%FT%TZ)" | tee -a "$out/status.log"
  fi
}
r2=15852e8c16360a2fea060d615a32b45270f8a8fc
r4=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
run_variant 2b-fp16 Qwen/Qwen3.5-2B "$r2" fp16 0
run_variant 2b-int8 Qwen/Qwen3.5-2B "$r2" int8 0
run_variant 2b-int4 Qwen/Qwen3.5-2B "$r2" int4 0
run_variant 2b-prune20 Qwen/Qwen3.5-2B "$r2" fp16 0.2
run_variant 2b-prune50 Qwen/Qwen3.5-2B "$r2" fp16 0.5
run_variant 4b-int4 Qwen/Qwen3.5-4B "$r4" int4 0
run_variant 4b-int8 Qwen/Qwen3.5-4B "$r4" int8 0
run_variant 4b-fp16 Qwen/Qwen3.5-4B "$r4" fp16 0
