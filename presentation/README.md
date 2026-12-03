# Presentation assets and evaluation notes

Generated files are stored under the ignored local directory `data/presentation/` because they contain dataset-derived media. `ablation-table.md` and `ablation-table.csv` contain the eight-configuration results; `pareto-coverage-latency.png` and `.svg` contain the plot. The blue videos have no text or side panels. Run `presentation/create_ablation.py`, `presentation/render_reference_paths.py` and, after diagnostic ROS path capture, `presentation/render_planned_paths.py` from the repository root to regenerate them. The plot uses the locally installed Arial when available; the generated figure on this machine used Arial. If the font is unavailable the script reports its fallback. Axes in the plot show only numeric ticks: horizontal = median inference seconds (lower is better), vertical = mask coverage percent (higher is better). Axis ranges are deliberately zoomed (10.2–16.1 seconds and −2–35%) to separate nearby points; do not interpret an origin outside the visible range as zero. Marker shapes and their model/technique mapping are in the accompanying table. Filled blue markers are non-dominated; the connecting line is a visual guide and does not imply intermediate configurations exist.

## Quantitative proxy

Use the existing eight paired TartanAir samples only, for all eight model configurations. For each case compute the number of pixels of the target **semantic class** in the selected 3×3 cell divided by the total number of visible target-class pixels. Assign zero to invalid, missing, or below-threshold gate responses. Report the mean of the eight fractions as a percentage, alongside median per-case preprocessing-plus-generation latency, peak PyTorch allocated GPU memory, and valid-response count. The table includes both FP16 baselines and reductions; pruning is per-layer unstructured magnitude pruning of language transformer linear weights stored densely, without sparse speedup. INT4 is bitsandbytes NF4 and INT8 is bitsandbytes, not the paper's TensorRT INT4. Same 640×640 RGB frames, one recorded prediction per configuration, single reference-kernel run on a shared RTX A2000. There is no warmup average or confidence interval in these eight cases. Cases are preselected and labels may include multiple object instances, so the score is **class-pixel coverage**, not human alignment, trajectory correctness, detection precision, official dataset score, flight success, or proof of model improvement. It can penalize an object that crosses cell boundaries even for its best possible cell.

The reported Pareto front compares the two chosen quantities only: lower measured median latency and higher mean mask coverage. The 2B 20%-pruned and 4B INT4 points are non-dominated on this tiny dataset. GPU memory is included in the table but is not a Pareto axis; different objectives or more data could change the front. Every case exceeded the three-second live freshness limit; the score is an offline localization proxy and is not a live goal success rate. Full per-case values are in `ablation-per-frame.json`.

## Clean videos

- `house-reference-path.mp4` and `diner-reference-path.mp4` show 78 and 80 actual consecutive TartanAir RGB frames at the dataset's 10 Hz. The blue line represents **recorded future camera positions** transformed into the current camera frame, with projected points occluded by the dataset depth hidden. This is dataset reference motion, not the VLM/planner path, not an instruction-conditioned target, and not real flight. RGB content is unchanged; the blue overlay is the only annotation. `*-smooth.mp4`, if present, is a 30 fps motion-interpolated visual copy, not additional observations. Interpolation can create artifacts and is not used for evaluation.
- `fridge-planned-path.mp4` and `seat-planned-path-held-input.mp4` show sampled points of the **actual ROS planner's B-spline** projected into the respective replay image, where visible. The path is a planned trajectory, not a flown or tracked one. The fridge has three source frames held one second each; the seat has ten held one second each. Some views collapse a straight path into a near-point because forward collinear positions project to nearly the same image pixel. Samples behind the camera or the observed depth are hidden. In the fridge record the path was accepted and then stopped on stale input within that frame's recording interval; the clip shows a snapshot of the prior plan. In the seat held-input replay a previously valid plan is hidden after a recorded failure; the final plan was active when recording ended. This renderer is deliberately text-free, so present the distinction and failure states verbally or in slide notes.

## Capturing the original planner's path

The default planner behavior is unchanged: a new optional ROS parameter `publish_debug_path` defaults to false. When enabled it publishes `/vln/debug_path` (a sampled `nav_msgs/Path`) after successful planning; this adds observability and does not modify the computed spline or controller. A separate image `vln-on-the-fly:visualization` was built for the experiment. `replay/ros_replay.py` can enable it with `REPLAY_DEBUG_PATH=1`; `REPLAY_SENSOR_HOLD=1` repeats the current pre-recorded sensor/pose values at 10 Hz until the next dataset frame. This zero-order hold is a replay diagnostic, not a new measurement or actual robot movement.

## Trajectory investigation

The previous replay published one sensor update roughly every 0.75 s, exceeding the planner's configured 0.5 s timeout. It accepted three goals and stopped three times on stale lidar/odometry. Repeating held inputs at 10 Hz in the same ten-frame diagnostic avoided those stale errors: two goals were accepted, one later stopped with `failed:tracking_error`, and the other was active when recording ended. It produced 215 command samples versus 40 in the earlier run; this does not establish successful tracking because the held and recorded poses did not follow the commands. The replay still resets VLM timestamps after 8–12 s inference; true online freshness would reject them. The change addresses a **replay starvation problem**, not proven planner quality or flight performance.

For a real improvement and defensible video, run a synchronized continuous 10 Hz dataset replay with actual capture timestamps, then a closed-loop simulator that updates vehicle pose and sensor observations in response to the planner commands. Compare goal acceptance, failure reasons, clearance and tracking error on matched scenarios; do not relax stale, collision or tracking checks to improve a figure. If cell-selected points are not on the intended object, evaluate instance grounding/segmentation as a separately reported ablation against the original cell-median baseline; do not call the reference camera trajectory a successful planned path.

## Continuous diner diagnostic (2026-12-02)

`data/presentation/diner-continuous-planner.mp4` contains frames 195–264 of AmericanDiner P005, rendered at 10 fps with no side panel or text. It overlays the actual planner's captured spline while active, removing it when the planner reports a terminal event; the overlay is not an executed trajectory. The sampled 4B predictions from the existing ten-frame experiment were artificially retimestamped; later frames have no new predictions. The path is near the left image edge and warrants geometric and semantic review, not presentation as a successful trajectory.

`replay/ros_continuous.py` is an isolated diagnostic fork of the original replay, publishing changing recorded pose and depth-derived cloud at a target 10 Hz instead of holding sparse frames. Measured frame-to-frame median 0.110 s, maximum 0.116 s (so slower than exact 10 Hz); 70 frames, one accepted goal at frame 197, one captured path, 49 commands, tracking error at frame 206, no reported completion. Video contains 9 frames with active, visible paths. Recorded poses do not respond to commands, so the tracking error cannot determine whether a responsive vehicle would fail. No safety threshold was relaxed. This also cannot establish online inference because the recorded answers are artificially retimestamped.

To reproduce using existing archives, predictions, diagnostic Docker image and manifest `data/replay/pilot/seat-continuous.jsonl` (frames 195–264, same schema as `seat-10frames.jsonl`):

```bash
python3 replay/prepare.py data/replay/pilot/seat-continuous.jsonl data/replay/pilot/frames-seat-continuous
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros-replay-continuous -e ROS_DOMAIN_ID=138 -e REPLAY_DEBUG_PATH=1 \
  -v "$PWD:/workspace" -w /workspace vln-on-the-fly:visualization \
  python3 replay/ros_continuous.py AmericanDiner AmericanDiner-seat-continuous \
  /workspace/ablation/results/seat-10frames-4b-sampled.jsonl \
  /workspace/data/replay/pilot/seat-continuous.jsonl /workspace/data/replay/pilot/frames-seat-continuous
python3 presentation/render_continuous.py
```

The manifest is ignored local data; recreate it from the first record in `seat-10frames.jsonl`, setting frame indices 195–264, IDs `AmericanDiner_P005_%06d_seat` and image paths `images/AmericanDiner_P005_%06d.png`. The saved raw input images are read from the dataset ZIP by the renderer.

## Scene selection previews

`python3 presentation/render_scene_previews.py` renders each locally downloaded TartanAir RGB trajectory as an unannotated 10 fps H.264 MP4 in `data/presentation/scene-previews/`. These videos show dataset camera motion only: there is no predicted or planned trajectory overlay. `inventory.json` records frame counts and durations. The 5 diner and 7 house videos were checked for frame count and frame rate.

## Scene reference-path comparisons

`python3 presentation/render_scene_reference_paths.py` projects future recorded camera positions from each locally available trajectory onto consecutive RGB frames, suppressing sampled points behind depth surfaces. Outputs and `inventory.json` are under `data/presentation/scene-reference-paths/`. These are **recorded dataset camera paths**, not VLM outputs or planner trajectories, and must not be presented as successful navigation. Rendered line segments interpolate between valid points, so the overlay is not a collision check. Every MP4 has the full source frame count at 10 fps. House P002 and P005 had lines in 90/134 and 82/118 frames; diner P005 had lines in 219/342 frames. Other sequences had less visible coverage. This is a visibility statistic, not a quality or navigation metric.
