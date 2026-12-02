#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cache="${VLN_HF_CACHE:-$HOME/.cache/vln-ablation}"
mkdir -p "$cache"
docker run --rm --gpus "${VLN_GPUS:-device=0}" --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e HF_HOME=/cache -e HF_HUB_OFFLINE=0 -e TRANSFORMERS_OFFLINE=0 \
  -v "$cache:/cache" -v "$root:/workspace" -w /workspace vln-ablation:local "$@"
