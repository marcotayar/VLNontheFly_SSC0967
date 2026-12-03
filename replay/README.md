# TartanAir dataset replay: initial two-sequence pilot

This adapter exercises the repository's `RegionGate` and `mira_vln_ego` planner in the existing `vln-on-the-fly:humble` ROS container. Each sequence runs in a separate Docker container with `--network none` and its own ROS domain. The original ROS surface selection, three-vote consensus, gate thresholds and planner parameters are used. The local response-parser change described in `WORK_REPORT.md` is present: it accepts complete fenced JSON. No detector, segmentation model, or oracle mask is used to select the point or goal.

## Scope and limits

This is an **offline diagnostic**, not the repository's full onboard system or a flight. The Jetson-only TensorRT inference node is unavailable on this workstation. We ran the desktop Hugging Face Qwen3.5-2B bitsandbytes NF4 model separately, on each of six consecutive frames, and injected its saved raw responses into ROS. At replay time, answers were deliberately assigned fresh timestamps to test downstream components, so the gate's freshness result is artificial. Each actual inference took 7.85–8.75 s, exceeding the configured 3 s limit: with its true capture timestamp the gate would reject every one. The desktop runner uses greedy decoding, unlike the original TensorRT node's sampled decoding, so results do not characterize Jetson inference.

The input cloud is a stride-4 projection of TartanAir's **front-camera depth**, not a real Livox scan; the camera center is assumed to equal both the body and lidar origin. Camera poses are simulated ground truth, converted from dataset NED into ROS ENU. This makes visualization possible but does not validate actual extrinsics, sensor alignment, visibility, lidar coverage, or onboard operation. Captured image frame indices are consecutive at the dataset rate; ROS replay is not real-time and each video holds each of three images for two seconds for inspection. There is no physical vehicle, and no position commands are sent to one.

## Results

- **ArchVizTinyHouseDay, fridge, frames 3–5:** all three desktop answers selected TOP-LEFT with confidence 0.99. The three selected cells contained 34.7%, 29.1%, and 25.8% of the target class's visible mask respectively; selected depth points fell on the semantic class in 2/3 frames. The actual gate published one goal after the third answer. The actual planner accepted it, published 14 sampled position commands, then reported `failed:stale_lidar_or_odom` when the three-frame replay stopped providing data. It did not reach the goal. The stale stop is a replay-input limitation, not evidence of successful navigation.
- **AmericanDiner, seat, frames 201–203:** all three raw answers omitted `confidence`; the gate reported `no_confident_region` each time and published no goal. The masks exist, but a compliant grid choice and selected surface are unavailable, so no grid/mask score is reported for those cases.
- Ground truth masks are semantic **class** annotations, potentially combining multiple objects; they are not instruction-matched goal coordinates or flight success labels. `target_mask_fraction_in_cell` is the fraction of all class pixels falling in the selected grid cell, not IoU or an official benchmark. `surface_hits_target_class` scores the actual selected point against that class mask. Six images from two short indoor sequences are a demonstration, not a statistically meaningful evaluation.

## Artifacts

- `data/replay/results/ArchVizTinyHouseDay/camera_overlay.mp4` and `data/replay/results/AmericanDiner/camera_overlay.mp4`: camera-frame overlays with grid, class mask, projected cloud, selected point, ROS gate/planner events and the published goal or position commands **when they project into the camera view**. When no marker is visible, it may be out of view or absent; the ROS JSON has authoritative values.
- Each sequence folder contains `ros-results.json`, `metrics.json` and `planner.log`. `data/replay/pilot/manifest.jsonl` lists the frames; sampled clouds, masks and poses are in `data/replay/pilot/frames/`.
- Desktop raw Qwen answers and per-frame actual timings are in `ablation/results/replay-sequences-2b-int4.jsonl`. These generated results and dataset files are ignored by Git; preserve them separately.

## Reproduce

`python3 replay/prepare.py` prepares the known six frames from previously downloaded TartanAir RGB/depth/semantic archives. Generate independent per-frame Qwen predictions using `ablation/run.sh` and `data/replay/pilot/manifest.jsonl` (the current replay expects `ablation/results/replay-sequences-2b-int4.jsonl` and will not overwrite inference outputs). Build or use the existing `vln-on-the-fly:humble` image, then run each sequence with a writable ROS log directory and no network:

```bash
for env in ArchVizTinyHouseDay AmericanDiner; do
  docker run --rm --network none --user "$(id -u):$(id -g)" \
    -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros-replay-log -e ROS_DOMAIN_ID=137 \
    -v "$PWD:/workspace" -w /workspace vln-on-the-fly:humble \
    python3 replay/ros_replay.py "$env"
done
python3 replay/render.py
```

The script overwrites the replay result files; save earlier results before repeating. A fuller evaluation needs longer streams at the dataset rate, actual inference or explicitly modeled true latency, more representative and independently reviewed samples, quantitative metric definitions appropriate to the task, and real lidar/vehicle calibration or an explicitly validated simulator. A planner status of `accepted` is not equivalent to reaching the goal.

## Kinematic closed-loop diagnostic

`replay/closed_loop_diagnostic.py` provides a CPU-only, isolated planner/controller integration check using the accepted goal and frame 5 point cloud from the continuous house diagnostic. It bypasses the VLM and gate, republishes one frozen world-frame RGB-D cloud, and feeds the planner odometry from a bounded point-vehicle controller that follows position and velocity commands. The controller is an idealized kinematic model, not a drone flight dynamics model; the cloud is not raycast from the simulated positions, attitude is fixed, and unknown or newly visible obstacles are not modeled. Never connect this diagnostic to a physical robot.

On the local run the planner accepted and reported `reached` after about 3.89 s; initial goal distance 0.582 m, final simulated distance 0.00022 m, and sampled command-to-position error at most 0.0041 m. The small error reflects the idealized controller and should not be interpreted as real flight accuracy or collision safety. Raw trace, statuses and path: `data/replay/results/ArchVizTinyHouseDay-fridge-kinematic/result.json`. This is a component integration check, not full pipeline validation. A proper next step is a responsive simulator with drone dynamics and sensor observations rendered or raycast from each simulated pose, followed by evaluation of obstacle clearance, tracking and goal completion.

After generating the house continuous data as described in `presentation/README.md`, reproduce without GPU access:

```bash
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros-closed-loop -e ROS_DOMAIN_ID=140 \
  -v "$PWD:/workspace" -w /workspace vln-on-the-fly:visualization \
  python3 replay/closed_loop_diagnostic.py
```
