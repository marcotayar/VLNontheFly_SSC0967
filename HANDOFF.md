# Project handoff — 2026-12-02

## Objective and decisions

Reproduce the original VLN-on-the-Fly pipeline offline on TartanAir before drawing conclusions about model size, quantization, and pruning. Felipe requested a mask-based quantitative proxy, a table of reduction technique versus computational performance and metric, a Pareto plot, and qualitative videos projecting paths into the camera image. Presentation media should use a blue palette, Arial where text is necessary, little or no text, and no clutter. The user wants smoother, clearer videos and better trajectories, especially for the diner/seat sequence. Preserve the original pipeline as a baseline; distinguish improvements and diagnostic adaptations from faithful reproduction.

## Location and Git

- Repository: `/home/hipolito/VLNontheFly_SSC0967`; remote `https://github.com/marcotayar/VLNontheFly_SSC0967`; branch `tartanair-replay-ablation`; earlier replay evaluation commit `c33da6b`.
- GitHub account requested: `MHC-CodeSmith`; existing branch commits use Matheus Hipólito Carvalho as author and committer. Do not reintroduce Codex in author or branch names.
- Presentation and diagnostic sources: `mira_vln_ego/src/lidar_planner.cpp`, `replay/ros_replay.py`, `replay/ros_continuous.py`, and `presentation/`. Check `git status` for subsequent changes from other work.
- `data/` and `ablation/results/` are Git-ignored; datasets, model weights, generated media, and credentials must not be committed. Hugging Face credentials exist locally; do not expose them.

## Current evidence and outputs

- `data/presentation/ablation-table.md` and `.csv`, `pareto-coverage-latency.png` and `.svg`: eight configurations, **8 TartanAir samples each**. Proxy is the fraction of the semantic target-class mask inside the selected grid cell, averaged per sample; rejected/missing/low-confidence outputs score zero. It is not a navigation-success metric, and class masks may include multiple instances. Full details: `presentation/README.md` and `data/presentation/METHODS.md`.
- Observed median preprocessing + generation latency / mean mask coverage: 2B FP16 10.79 s / 12.0%; 2B INT8 12.93 s / 27.8%; 2B NF4 10.80 s / 10.7%; 2B dense 20% magnitude pruning 10.75 s / 24.8%; 2B dense 50% pruning 11.25 s / 0%; 4B FP16 11.80 s / 29.1%; 4B INT8 15.47 s / 29.1%; 4B NF4 11.68 s / 29.1%. Pareto candidates on these two axes: 2B 20% pruning and 4B NF4. Tiny sample, uncontrolled GPU conditions; pruning zeros dense weights and does not itself guarantee acceleration.
- All measured requests exceeded the original 3 s freshness window. Desktop Qwen and bitsandbytes are not the original Jetson TensorRT implementation; precomputed predictions are retimestamped for **offline downstream diagnostics**, not live performance. No completed flight or real-time validation is established.
- `data/presentation/house-reference-path.mp4` and `diner-reference-path.mp4`: recorded future camera trajectories projected onto 78/80 observed frames at 10 fps. `*-smooth.mp4` versions use motion interpolation to 30 fps, not additional observations. These are dataset reference paths, **not model or planner predictions**.
- `data/presentation/fridge-planned-path.mp4` and `seat-planned-path-held-input.mp4`: actual captured planner B-splines overlaid in camera view; these are planned paths, not tracked/flown trajectories. Seat input uses a repeated sensor hold; no completion was demonstrated. Videos are text-free so explain this distinction alongside them.
- Pose/depth alignment checked using feature reprojection: median approximately 0.91–1.55 px over 316–1,235 depth-consistent feature pairs per sample; see `review/VALIDATION.md`. TartanAir masks are semantic ground truth, while recorded trajectories are not instruction-matched goal labels. RGB-D point clouds, static sensor-frame assumptions, and simulated poses differ from real drone sensing.

## Replay and diagnostic changes

- Existing adapters: `replay/prepare.py`, `replay/ros_replay.py`; original gate and planner remain in the ROS pipeline. `mira_vln/scripts/projection.py` accepts fenced JSON and numeric strings.
- Added `publish_debug_path` to `mira_vln_ego/src/lidar_planner.cpp` (default false): publishes sampled planner B-splines on `/vln/debug_path` without changing planning or safety. Set `REPLAY_DEBUG_PATH=1` to capture them. Built local diagnostic image `vln-on-the-fly:visualization`; normal images include `vln-on-the-fly:humble` and `vln-ablation:local`.
- Set `REPLAY_SENSOR_HOLD=1` to republish the latest replay pose/cloud at 10 Hz; this is a diagnostic zero-order hold, not fresh sensor data or closed-loop motion. Sparse seat replay had three accepted goals but stale lidar/odom failures. Held-input replay had two accepted goals, one later tracking error, and one still active at the end; 215 commands, no goal completion. Logs: `data/replay/results/AmericanDiner-seat10-path/ros-results.json` and `data/replay/results/AmericanDiner-seat10-hold/ros-results.json`.
- `presentation/create_ablation.py`, `presentation/render_reference_paths.py`, and `presentation/render_planned_paths.py` generate the local assets. Raw eight-configuration results: `ablation/results/study-gate-freshness/`; TartanAir data: `data/tartanair/raw/`; AerialVG data: `data/aerialvg/`.
- Seven ROS/parser tests and `git diff --check` passed for the diagnostic changes. The ROS build reported an existing upstream `getMeanVel` missing-return warning. Machine has two RTX A2000 12 GB GPUs.

## Next steps

1. Inspect the videos and overlay geometry with Felipe; improve legibility and include many genuinely consecutive frames. Keep reference, planned, and executed paths clearly distinguished in accompanying material.
2. Fix the underlying trajectory evaluation: replay synchronized continuous sensor frames and poses at their actual cadence, then use a closed-loop simulator that updates pose in response to commands. Diagnose tracking error and stale data without weakening safety checks. Compare to the untouched original pipeline.
3. Expand and manually review diverse held-out samples; evaluate semantic-mask proxy limitations, instance ambiguity, and alternative metrics before making performance claims. Repeat controlled latency/memory measurements and document hardware, decoding, failure rates, and uncertainty.
4. Review all uncommitted changes and outputs with `git status`, run relevant checks, and commit/push only the intended source/docs if requested. Generated datasets and large media remain local unless explicitly arranged otherwise.

## Continuous diner diagnostic — latest

`replay/ros_continuous.py` and `presentation/render_continuous.py` add a separate open-loop sensor replay and a text-free video of actual planner path over 70 consecutive diner frames. See `presentation/README.md` for command, caveats, and manifest recreation. Output `data/presentation/diner-continuous-planner.mp4` (7 s, 10 fps), records `data/replay/results/AmericanDiner-seat-continuous/ros-results.json`. Actual publish-loop frame interval median 0.110 s, max 0.116 s. One goal accepted at 197, planner tracking error at 206, 49 commands, no completion; 9 frames show the active path near the left image edge. Poses follow the recording rather than commands and predictions are retimestamped; this does not prove navigation or live operation. Next inspect projection/grounding and run a responsive closed-loop simulator before claiming improved trajectories.
