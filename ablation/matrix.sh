#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
  echo 'Usage: ./ablation/matrix.sh MANIFEST RUN_NAME' >&2
  exit 2
fi
manifest="$1"
run_name="$2"
if [[ ! "$run_name" =~ ^[A-Za-z0-9_-]+$ ]]; then
  echo 'RUN_NAME must contain only letters, numbers, underscores or hyphens' >&2
  exit 2
fi
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p "ablation/results/$run_name"
for spec in 'Qwen/Qwen3.5-2B fp16' 'Qwen/Qwen3.5-2B int8' 'Qwen/Qwen3.5-2B int4' 'Qwen/Qwen3.5-4B int4'; do
  read -r model precision <<< "$spec"
  size="${model##*-}"
  ./ablation/run.sh --manifest "$manifest" --model "$model" --precision "$precision" \
    --output "ablation/results/$run_name/${size}-${precision}.jsonl" --repeats "${VLN_REPEATS:-1}" --warmup "${VLN_WARMUP:-1}"
done
python3 ablation/summarize.py "ablation/results/$run_name/"*.jsonl
