# Isaac Sim integration preparation

## Status

This is a **prepared ROS adapter**, not a completed or validated Isaac simulation. It converts simulator sensor messages to the existing region gate and lidar planner interfaces, and forwards planner position commands to a simulator-only topic. Geometry unit tests and a synthetic ROS smoke test pass inside the existing `vln-on-the-fly:visualization` container with DDS isolated using `--network none`. No Isaac process, rendered room, flight dynamics, PX4/Pegasus backend, controller, live VLM, or closed-loop navigation has been implemented or tested here. GPUs were left available for the concurrent ablation work.

## Required simulator contract

All four input messages must use **exactly the same nonzero acquisition timestamp** and be published at a rate sufficient for the planner's 0.5 s sensor timeout. They must describe the same sensor capture and the clock must match the ROS nodes' clock. The adapter uses exact synchronization; it never rewrites timestamps to fake synchrony.

| Input | Type | Meaning |
| --- | --- | --- |
| `/sim/camera/rgb` | `sensor_msgs/Image` | Rectified RGB camera image; dimensions match depth and calibration |
| `/sim/camera/depth` | `sensor_msgs/Image` | Little-endian `32FC1` optical-axis Z depth in metres, same viewpoint/intrinsics as RGB; radial distance is not equivalent |
| `/sim/camera/info` | `sensor_msgs/CameraInfo` | Rectified intrinsics for this exact capture |
| `/sim/odometry` | `nav_msgs/Odometry` | Pose in `odom` ENU, orientation and linear twist in `base_link`; header `odom`, child `base_link` |

Bridge outputs `/front_camera/rect/image_rect`, `/front_camera/rect/camera_info`, `/cloud_registered`, `/lio/odometry`, and TF `odom → base_link → front_camera_optical_frame` plus `base_link → lidar_link`. The cloud is computed from the depth camera, expressed in `odom`, and sampled at stride 4, range 0.25–6 m. It is **not a Livox scan**; limited camera field of view and range can prevent mapping or safe planning. The planner also filters points using configured lidar field of view. A more faithful integration should publish a calibrated simulated lidar instead.

The default camera optical-to-body transform assumes co-located axes: optical right/down/forward maps to body right/down/forward (`base_link` x forward, y left, z up). Override `camera_translation_body` and `camera_quaternion_body` with the actual simulator mounting extrinsics. `lidar_translation_body` defaults to zero and the lidar rotation is identity. Calibrate before interpreting any results. Measurements are republished with original stamps. The bridge does not transform an incorrectly framed odometry message; it rejects it.

The planner publishes `/vln/pos_cmd` (`quadrotor_msgs/PositionCommand`); the adapter forwards valid `odom`-frame commands to `/sim/vln/position_command`. A **separate simulated flight controller must be written/configured** to consume position, velocity, acceleration and yaw commands and drive the virtual vehicle. It must apply stale-command handling and report real simulated odometry. Merely forwarding this message does not make the vehicle fly.

Use a separate isolated network namespace and ROS domain with simulator-specific topics and no robot or real flight controller attached. For multiple containers sharing one isolated network namespace, arrange DDS discovery explicitly; `--network none` on separate containers does not connect them to each other. Never bridge `/sim/vln/position_command` to flight hardware. On simulated time, publish `/clock` and set `use_sim_time:=true` consistently on bridge, gate, planner, inference and simulator participants. Do not retimestamp delayed VLM predictions; the 3 s gate timeout remains in force.

The repository's `vln.launch.py` starts `region_inference`, which is the original Jetson/TensorRT engine; the existing workstation ROS images were built with inference disabled. A compatible live inference node and valid engines (or a clearly documented desktop substitute with honest timings) are still required for end-to-end testing. The bridge does not generate predictions. The previously saved offline answers exceeded the live freshness limit and must not be relabelled as fresh.

## Checks

```bash
python3 -m unittest discover -s simulation/isaac -p 'test_geometry.py' -v
python3 -m py_compile simulation/isaac/*.py

docker run --rm --network none --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros-isaac-bridge-smoke -e ROS_DOMAIN_ID=141 \
  -v "$PWD:/workspace" -w /workspace vln-on-the-fly:visualization \
  python3 simulation/isaac/smoke_bridge_ros.py
```

To run the adapter itself in an already provisioned **isolated simulation ROS environment**, source the ROS workspace containing `quadrotor_msgs` and run:

```bash
python3 simulation/isaac/ros_bridge.py --ros-args -p use_sim_time:=true
```

## Next work

1. Choose or build a spacious licensed 3D room with a distinguishable target; downloaded TartanAir archives are recorded images/depth/poses, not interactive scene assets.
2. Implement and verify an Isaac-side publisher that captures and timestamps RGB, rectified calibration, optical Z depth, odometry, and `/clock` together; verify optical frames, intrinsics, extrinsics, measurement units, and timestamp alignment numerically.
3. Integrate a simulated quadrotor and dynamics/controller (e.g. Pegasus/PX4), mapping and testing command semantics. Instrument setpoints, actual pose, goal status, collision and clearance. Verify isolated hover and simple waypoint tracking before attaching the planner.
4. Run the unmodified gate/planner with genuine live model outputs and preserved capture stamps. Record the rendered onboard view, overlaid planner path, commanded versus actual motion, collision and goal outcome. Label any desktop-model or depth-cloud substitutions.

Local Isaac Sim 5.1.0 Docker image exists. Pegasus and a compatible room are not established as installed or tested. Useful official references: https://docs.isaacsim.omniverse.nvidia.com/5.1.0/ros2_tutorials/tutorial_ros2_camera.html and https://github.com/PegasusSimulator/PegasusSimulator.

## GPU 0 startup check

On 2026-12-03, `smoke_isaac.py` was run with Docker `--network none --gpus 'device=0'`; NVIDIA tooling and the Isaac log listed only GPU UUID `GPU-133bd2c1-fe16-cb71-9472-ab928025fa19`. GPU 1 was not exposed to the container. The 5.1.0 image reached app-ready but segfaulted inside `librtx.scenedb.plugin.so`; retrying without `CUDA_VISIBLE_DEVICES` reproduced the crash. Logs: `/tmp/vln-isaac-smoke.log` and `/tmp/vln-isaac-smoke-retry.log`.

The local `spot-isaac-sim:6.0.0` image reached app-ready and completed 60 updates with a procedural cube on GPU 0 (`ISAAC_SMOKE_OK`, log `/tmp/vln-isaac6-smoke.log`). The log also reported failure to create an NGX context; shutdown hung and the temporary container was stopped. This verifies basic headless startup and updates only: no camera image, visual quality, physics, ROS, or planner integration was verified. Investigate renderer/driver and clean shutdown before treating either image as production-ready.

## Isaac 6 camera capture attempt

`camera_smoke_isaac6.py` builds a small procedural room and requests synchronized RGB plus `distance_to_image_plane` depth through Isaac 6's `RtxCamera`/`CameraSensor`. GPU-0-only, network-isolated run reached scene, camera, and sensor creation, but produced no frame after more than two minutes. A separate instrumented retry emitted a Python stack trace inside `SimulationApp.update` after 60 s. Logs: `/tmp/vln-isaac6-camera.log` and `/tmp/vln-isaac6-camera-debug.log`. Both temporary containers were stopped; no RGB/depth capture was produced. The cause is not established; NGX initialization warnings also appear, but no causal link is proven. The attempted runs used up to four CPU cores while GPU 1 evaluation was active; timing-sensitive results collected during this period may be affected. Next investigate renderer initialization, shader cache, compatible driver/image, and CPU requirements, without claiming the simulator bridge or flight works.

A physical-display workaround was attempted on 2026-12-03 with Isaac 6 GPU 0; this also segfaulted after camera setup. See `/tmp/vln-isaac6-display.log`. Isaac 5.1's crash is consistent with, but not proven to be caused by, using host driver 595 instead of NVIDIA's tested 580 series; see https://forums.developer.nvidia.com/t/enable-cameras-casues-unknown-failure-on-headless-server/366918/2. Driver changes would affect other workloads and were not made. A separate MuJoCo fallback ran the gate and planner with scripted perception; see `simulation/mujoco/README.md` for exact scope and limitations.
