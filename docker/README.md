# Workstation container

This image builds the LiDAR planner and region gate on ROS 2 Humble. It fetches `quadrotor_msgs` from the paper's upstream repository at the commit pinned in the Dockerfile. The message definition must be checked against the MIRA workspace before connecting to its ROS network. It does not include the Jetson-only TensorRT Edge-LLM inference executable, model engines, camera, lidar, odometry, calibration, or flight controller.

```bash
docker build -f docker/Dockerfile -t vln-on-the-fly:humble .
docker run --rm -it --network host vln-on-the-fly:humble
# Inside the container:
ros2 launch mira_vln lidar_planner.launch.py
```

The planner requires the configured point-cloud, odometry and TF topics. Merely launching it without those inputs is a smoke test, not navigation. `--network host` allows ROS 2 discovery on Linux; use an isolated ROS_DOMAIN_ID when testing on a shared network. Do not connect the output to a vehicle without the project's integration and safety checks. For the full VLM pipeline follow the main README on a Jetson with the matching MIRA workspace, Edge-LLM build, and engines created on that device. The included paper flight video validates the paper's original setup, not this repository's LiDAR adaptation or any new ablation.

To run the existing tests:

```bash
docker run --rm vln-on-the-fly:humble bash -c 'cd /opt/vln_ws && colcon test --packages-select mira_vln && colcon test-result --verbose'
```

The corrected parser is included in the rebuilt `vln-on-the-fly:humble` image and the new stopped container `vln-on-the-fly-gate-fixed` (`docker start -ai vln-on-the-fly-gate-fixed`). The older stopped container `vln-on-the-fly` retains its original image; it was preserved, not replaced. The gate accepts one complete JSON object, optionally fenced, numeric confidence strings and `MIDDLE-CENTER` as `CENTER`, and rejects malformed/ambiguous output, out-of-range confidence, `NONE` as a goal, and stale timestamps. Existing depth, TF, calibration, consensus and planner checks remain in place. The offline ablation calls the same parser and records parser acceptance and a latency lower-bound check for the configured three-second freshness window. This lower bound cannot prove a live result is fresh: acquisition, queueing, transport, and exact ROS clock behavior are not measured.
