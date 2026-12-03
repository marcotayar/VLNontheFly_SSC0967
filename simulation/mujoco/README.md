# MuJoCo fallback: simulated gate and planner smoke test

The Isaac 5.1 and 6.0 camera tests failed on this machine (see `simulation/isaac/README.md`). This is a separate, simplified fallback to exercise the **existing ROS region gate, planner and `/sim/vln/position_command` bridge** with live rendered RGB-D and continuously updated simulated odometry. It is not Isaac Sim, a real flight, or a full paper reproduction.

The 3D room has a blue box on a table. MuJoCo simulates a force-driven spherical body with collision geometry and a simple position/velocity controller. It is not a quadrotor: there are no rotor, aerodynamic, attitude-control, PX4, or lidar dynamics. The object selection is three deliberately scripted `CENTER` responses with confidence 0.95; **no VLM inference runs**, and therefore the VLM's accuracy or latency is not measured. The bridge converts simulated optical-axis depth into a camera-derived cloud. All of the planner's configured freshness and safety thresholds remain enabled.

Local successful run: `data/mujoco/pipeline-smoke/result.json` and `planner.log`. The real gate emitted `goal_sent`; the real planner reported `accepted` then `reached` 10.05 s later. The 1.50 m goal was approximately 0.021 m from the final sampled simulated position; the simulated body recorded no contacts. There were 129 camera frames, with physics advancing 11.89 s during the 13.35 s wall-clock diagnostic. This result demonstrates only this simplified case; the scripted cell and RGB-D cloud differ materially from the paper's live VLM/lidar flight pipeline.

`data/presentation/mujoco-room-planner.mp4` shows the **actual rendered onboard frames** from this run with the recorded planner spline projected in blue, using the recorded vehicle position and fixed camera attitude. The video uses nominal 10 fps and does not exactly reproduce uneven wall-clock frame intervals; no new observations were added. The line is not depth-occlusion checked and is a planned path, while camera motion comes from the simulated vehicle. Frames outside the recorded active-path interval have no overlay. `render_pipeline.py` constructs the clip; it checks that the count of stored frames and pose trace samples match. Do not present it as video of a real drone or model inference.

## Reproduce on this machine

The image `vln-mujoco:local` was built from the existing ROS diagnostic image using `simulation/mujoco/Dockerfile`; it adds EGL libraries. MuJoCo and its Python dependencies are mounted from the host installation, which makes this a **machine-specific prototype**, not a portable or pinned environment. The image requires GPU 0 and renders in a network-isolated container. Output files at `data/mujoco/pipeline-smoke/` are overwritten; preserve runs before repeating.

```bash
docker build -f simulation/mujoco/Dockerfile -t vln-mujoco:local .
docker run --rm --network none --gpus 'device=0' --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros-mujoco-vln -e ROS_DOMAIN_ID=142 \
  -e MUJOCO_GL=egl -e MUJOCO_EGL_DEVICE_ID=0 -e NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics \
  -e PYTHONPATH=/hostsite:/hostpyenv \
  -v /home/hipolito/.local/lib/python3.10/site-packages:/hostsite:ro \
  -v /home/hipolito/.pyenv/versions/3.10.11/lib/python3.10/site-packages:/hostpyenv:ro \
  -v "$PWD:/workspace" -w /workspace vln-mujoco:local \
  python3 simulation/mujoco/run_pipeline.py
python3 simulation/mujoco/render_pipeline.py
```

Next, integrate a real VLM without retimestamping and assess its measured freshness, replace the sphere with a calibrated quadrotor/controller and more faithful range sensors, verify safety/contact and timestamps, repeat across scenes and seeds, and test a representative living-room asset. Do not attach the bridge or commands to any real flight controller.

## Reconstructed TartanAir house and fridge prototype

`python3 simulation/mujoco/reconstruct_house.py` reconstructs a textured surface from **one** RGB-D observation: ArchVizTinyHouseDay P005 frame 25. The 25,600-vertex mesh has gaps and contains no geometry that was not visible in that image. `house_camera_smoke.py` tests its rendering. The mesh is used as **visual geometry only**, with collisions disabled; absence of contacts does not mean the path is collision-free. It is not the original interactive TartanAir environment.

`run_house.py` runs the existing ROS region gate and planner with RGB/depth rendered from the moving simulated camera and odometry from the simplified force-controlled sphere. Three scripted `CENTER` region responses are used, not live VLM inference; the source image's fridge semantic class occupies much of the center cell, but the exact gate-selected surface point was not recorded and has not been validated against that mask. The system's stop point is subject to the gate's 1.5 m local-goal limit. No real quadrotor, calibrated sensor, physical flight or validated collision model is involved.

Local result `data/mujoco/house-pipeline/result.json`: goal accepted at 3.48 s, planner reported reached at 13.55 s, goal approximately `[-0.364, 1.455, 1.2]` in local metres; last sampled simulated position was 0.018 m from the goal. `data/presentation/mujoco-house-planner.mp4` shows 124 actually rendered simulated camera images and the captured planner path in blue for the period it was active. The nominal 10 fps video does not preserve exact capture intervals; projected lines do not check occlusion. Black regions and visual artifacts are unobserved geometry, not real scene surfaces.

Run the same isolated Docker command above but use `python3 simulation/mujoco/run_house.py` after generating the mesh, then `python3 simulation/mujoco/render_house.py`. Results and frames in `data/mujoco/house-pipeline/` are overwritten on repeat. Next requirements: capture and compare the exact selected surface with the target semantic mask, reconstruct a more complete scene and collision geometry, use a calibrated drone dynamics/controller, and feed genuine VLM inference at real capture timestamps.

## Five-frame living room and sofa goal

`reconstruct_living_room.py` builds a higher-resolution, partial textured scene from P003 frames 20, 25, 30, 35 and 40, registered using the recorded dataset poses; the initial view is frame 25. These are incomplete, overlapping depth surfaces, not the original interactive house or a collision model. `living_camera_smoke.py` creates `data/mujoco/living-reconstruction/living-smoke.png`; `data/presentation/living-room-selected-sofa.png` marks the actual selected 3D point. This is a still view, not a flight or planned trajectory.

`run_living.py` drives the unchanged goal-generation method and the planner with simulated camera input and a scripted grid response; the simplified force-controlled sphere and visual-only, non-colliding scene limitations remain. For `MIDDLE-LEFT` with the default 0.8 m standoff, the gate-selected point projects to source P003 frame 25 pixel (123,411), whose semantic class is sofa (214). The planner rejected the resulting goal as `rejected:unknown_or_occupied`; diagnostic-only logging in `occupancyDiagnostic` identifies the **goal** as inside an inflated obstacle, while the starting cell was clear. A `BOTTOM-LEFT` attempt and an initial view anchored on frame 20 were also rejected. Increasing standoff to 1.2 m and 1.8 m did not make the tested goal acceptable. None of these runs produced a planner trajectory; no successful turn or obstacle avoidance was demonstrated. Per-run data is in `data/mujoco/living-pipeline/`, `living-bottom-left/`, `living-anchor20-run/`, `living-map-reason/`, `living-standoff12/`, and `living-standoff18/`. These are ignored local outputs.

Diagnostic image `vln-mujoco:diagnostic` is built with `simulation/mujoco/Dockerfile.diagnostic`; occupancy logs distinguish inflated obstacle, unknown, stale, and outside-map states without changing the decision. Default planner code holds commanded yaw at its value when a goal is accepted (`command_yaw_ = yaw_`), so rotation/turn-around is not implemented by the current planner even if a curved translational path is found. A credible turning demonstration needs a complete room with verified collision geometry, a safe map-aware approach goal, separately designed and tested yaw/control behavior, a realistic vehicle/sensor loop and actual VLM inference. Safety thresholds were not relaxed to make this case pass.


## Additional living-room viewpoints (2026-12-03)

With the same safety settings, frame-25 `CENTER` returned `within_standoff`, `MIDDLE-RIGHT` was rejected as inflated/occupied, and `BOTTOM-CENTER` was immediately marked reached for a goal only 0.038 m away. This is not a meaningful trajectory. The separate frame-35 reconstruction (`data/mujoco/living-anchor35/`) was tested with `MIDDLE-LEFT`, `MIDDLE-RIGHT`, `BOTTOM-LEFT` and `BOTTOM-RIGHT`; all four goals were rejected as unknown or occupied. Detailed data and planner logs are in `data/mujoco/living-scan-*/` and `data/mujoco/living-35-*/`. The non-colliding reconstructed geometry and scripted choices remain limitations, and none of these runs demonstrates a turn or successful obstacle avoidance.

The runner now stores each captured frame's simulated position, orientation and capture time in `frame_poses`, rather than assuming the independent position trace aligns one-to-one with frames. `VLN_TEST_DURATION_S` sets the wall-clock limit for diagnostic tests (default 30 seconds). No planner safety thresholds were modified for these tests.

## P003 frame 50: reachable goals (2026-12-03)

A five-frame reconstruction from P003 frames 40, 45, 50, 55 and 60, anchored at frame 50, was tested with the same simulation and planner checks. Scripted `CENTER`, `TOP-LEFT` and `TOP-CENTER` goals were accepted and reported reached; each is 1.5 m from the start, with final sampled position within approximately 0.02 m of its goal. `MIDDLE-LEFT`, `MIDDLE-RIGHT` and `TOP-RIGHT` were rejected as unknown/occupied. Results, poses, camera frames and planner logs are in `data/mujoco/living-50-*/`. The center selected surface corresponds approximately to P003 frame 50 pixel (336,373), semantic label 115; the semantic class and suitability as a named target have not been verified. The upper selections project to surfaces well above the vehicle, so they should not be represented as object-following successes.

`data/presentation/living-room-50-center.mp4` and `living-room-50-top-left.mp4` show recorded camera images with the real sampled planner spline projected using the per-frame recorded camera pose. `render_living.py` preserves capture timing approximately by resampling at 15 fps; frames are repeated, not new observations. The path overlay is not occlusion tested. These are nearly straight translations with fixed yaw: they do not demonstrate a turn, obstacle avoidance, object recognition, collision safety or a quadrotor. The underlying room mesh is incomplete and visual-only; geometry holes and warped surfaces remain visible. No VLM was run. `VLN_SEQUENCE`, `VLN_ANCHOR_FRAME` and `VLN_RECONSTRUCTION_FRAMES` select recorded data for reconstruction; set matching `VLN_RECONSTRUCTION_FRAMES` and `VLN_TEST_ASSET_DIR` when running `run_living.py`.

## P000 frame 5: simulated turn (2026-12-03)

Using P000 frames 0, 5, 10, 15 and 20, with a scripted `MIDDLE-RIGHT` grid response, `data/mujoco/living-p000-yaw2/result.json` records the gate's goal at [0.860, 1.229, 1.200] m, planner `accepted` then `reached`, and final recorded position [0.871, 1.244, 1.200] m. A separate experimental simulation-only `VLN_SIM_FACE_GOAL=1` controller applies yaw torque toward the accepted goal; yaw changed from 90 to about 55 degrees. This is custom controller behavior, not the repository planner's fixed-yaw command. The first turn run (`living-p000-yaw`) stopped at `failed:stale_lidar_or_odom`; a repeat completed with the same planner freshness and safety settings. This is not a test of the VLM, obstacle avoidance, drone dynamics, or collision safety; the point selected by the scripted cell was not verified as a particular object, and scene geometry has collision disabled.

`data/presentation/living-room-turn.mp4` rerenders the completed run at 640x640 and 24 fps from 55 recorded camera poses, interpolated between captures; intermediate frames are synthetic and not new sensor observations. The original blue planner spline is projected onto the simulated view without an occlusion test. The room is a partial RGB-D reconstruction with holes and artifacts. `render_living_smooth.py` performs the render; its asset and frame environment variables must match the reconstruction used. Run on the isolated `vln-mujoco:diagnostic` image with the same `PYTHONPATH`, `MUJOCO_GL` and GPU mounts as described above. The raw mp4v output can be transcoded with host `ffmpeg` for browser playback.
