# Handoff: VLN on the Fly ablation project

Last updated: 2026-12-02. Detailed work history and results: [WORK_REPORT.md](WORK_REPORT.md). The repository is `/home/hipolito/VLNontheFly_SSC0967` on `hipolito-Precision-5860-Tower`, a physical Ubuntu host (no VM was detected) with two RTX A2000 12 GB GPUs. The initial checkout was `639a55d`. The working tree contains uncommitted changes and untracked project files; preserve them. Dataset files and results may be ignored by Git, so do not assume a commit would capture them.

## User's goal

Make the repository runnable in containers on this machine and perform an ablation study of model size, quantization, pruning and latency using TartanAir and AerialVG. A flight video was proposed as eventual validation. The existing work is an offline pilot and synthetic ROS validation; it is not an operational end-to-end flight demonstration.

## What was done and where

- `docker/` contains a ROS Humble build for the gate and planner, using a pinned upstream `quadrotor_msgs`. Image `vln-on-the-fly:humble` was rebuilt after a parser fix. The earlier named container `vln-on-the-fly` has the old image; `vln-on-the-fly-gate-fixed` was created from the corrected image and was stopped at the last check. See `docker/README.md`.
- `ablation/` contains a separate GPU Docker runner, dataset preparation scripts, study scripts and documentation. Image `vln-ablation:local` depends on the pre-existing local base image `explora/m2-vlm:0.1.0`, so it is not independently portable. It uses Transformers and bitsandbytes, not the paper's Jetson TensorRT engine. Qwen3.5 2B and 4B weights are cached under `~/.cache/vln-ablation`; model revisions are pinned in the study.
- TartanAir data and AerialVG pilot data are under `data/`. The combined 16-case pilot manifest is `data/combined/pilot/manifest.jsonl`; preparation details are in `ablation/datasets/README.md`. User authenticated to Hugging Face for AerialVG; never print or copy credentials into a report.
- `mira_vln/scripts/projection.py` now shares response parsing with the offline runner and accepts complete fenced JSON, while preserving confidence and timestamp checks and the downstream sensor and goal checks. Parser unit tests and isolated synthetic ROS tests passed, including rejection of stale or uncalibrated input and a synthetic synchronized goal. See `mira_vln/test/` and `WORK_REPORT.md`.
- The original pilot is `ablation/results/study-20261201/`; its evaluator stripped Markdown fences unlike the original ROS gate, so don't mix its parser results with the corrected study. The corrected study and logs are `ablation/results/study-gate-freshness/`, with results summarized in its `REPORT.md`.

## Findings and limitations

The corrected study completed 128 requests: eight configurations over eight TartanAir and eight AerialVG cases each. It compared 2B and 4B FP16, INT8 and INT4, plus 2B FP16 with 20% and 50% unstructured magnitude pruning. The 50%-pruned model had zero parser-accepted outputs; the other configurations accepted 14–16 of 16. Exact provisional matches, per-dataset latency and GPU memory are in the corrected report. Labels are unreviewed or potentially ambiguous, there are no absent-target cases, and sample sizes are too small for scientific conclusions.

All 128 requests took longer than the gate's 3-second freshness limit even before acquisition, queueing and transport (minimum 5.33 seconds). A separate optimized-kernel smoke test had a 10.71-second median for one example, with only three recorded runs and overlapping GPU activity; it was not a controlled comparison. Pruning leaves dense tensors and provides no sparse acceleration or smaller dense allocation. Timings are workstation measurements, not Jetson results.

The repository's MIRA adaptation is lidar-based and differs from the paper's flown RGB-D/OptiTrack pipeline. Jetson-specific native inference is disabled in the desktop ROS image. No live desktop inference-to-ROS bridge has been installed, no real sensor integration has been validated, and no aircraft flight or video was produced. Do not treat offline parser success or a synthetic goal as live navigation validation.

## Next steps

1. Inspect the current working tree, hardware load and Docker state before making changes; existing files and results are user work. Read `WORK_REPORT.md`, `docker/README.md`, `ablation/README.md`, `docs/ABLATIONS.md`, and the corrected `REPORT.md` first. Some early README prose describes earlier stages, so prefer the corrected report for final pilot results.
2. Profile and improve the actual inference path on the intended hardware, using controlled load and repeatable warmups. Meet the existing freshness requirement before integrating with the gate; don't silently relax safety checks. Consider target-hardware-specific inference, measuring full pipeline age, TTFT and energy if required.
3. Implement and validate a live ROS inference bridge, then test real synchronized camera, lidar/point cloud, calibration and TF inputs and the planner in a safe environment before any aircraft operation. Validate the intended point-cloud alignment and hardware setup.
4. Build a research-grade evaluation: independently review labels, add absent-target examples, representative scene splits and adequate paired samples/repeats, report uncertainty and error rates, and investigate pruning and quantization combinations if desired. The current automatic grid matches and bitsandbytes quantization are not official AerialVG or paper TensorRT results.
5. Preserve raw datasets, model revisions, manifests, outputs, logs and environment details. The local Docker base image must be archived or replaced to reproduce elsewhere. No tests or experiments were rerun while writing this handoff.
