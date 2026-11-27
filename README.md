<div align="center">

# VLN on the Fly — SSC0967

### Embedded Vision-Language Navigation on the MIRA quadrotor

**SSC0967 - Inteligência Artificial Embarcada (2026)** · University of São Paulo (USP)

Based on *VLN on the Fly: An Onboard Vision-Language Navigation Stack for Aerial Robots* (IMAV 2026)

[![Project Page](https://img.shields.io/badge/Project-Page-2b9bff)](https://vln-on-the-fly.github.io/)
[![Paper](https://img.shields.io/badge/Paper-PDF-b31b1b)](https://vln-on-the-fly.github.io/assets/paper.pdf)
[![ROS 2 Humble](https://img.shields.io/badge/ROS%202-Humble-22314E)](https://docs.ros.org/en/humble/)

</div>

---

## Project

VLN on the Fly is an onboard, decoupled vision-language navigation (VLN) stack for aerial robots. Given an instruction such as *"go to the trash bin"*, it grounds the named object in the camera image, turns it into a 3D goal and plans a collision-aware trajectory to it. All computation runs on the drone. The stages stay separate (grounding, planning, control) so each one can be inspected, and a failure can be attributed to one of them.

The paper evaluated the stack on **MIRA**, an open-source micro-UAV for indoor research, using a RealSense D435i RGB-D camera and OptiTrack motion capture. Both were simplifying assumptions: the paper lists external odometry and depth-camera range as its main limitations. This project removes both. It runs the same method on MIRA's current onboard sensing, a Livox Mid-360 lidar with FAST-LIO2 odometry and a monocular front camera, so it no longer needs a depth camera or a motion-capture room.

| | Paper | This project |
|---|---|---|
| Platform | MIRA, Jetson Orin NX, Pixhawk 6C | MIRA, Jetson Orin, Pixhawk |
| Localization | OptiTrack fused by PX4 EKF2 | FAST-LIO2 (Livox Mid-360 + Pixhawk IMU) |
| Camera | RealSense D435i, RGB + depth | Monocular front camera, RGB |
| Goal depth | Median aligned depth in the selected cell | Lidar points projected into the selected cell |
| Planner map | Depth image | Lidar point cloud with ray clearing |

## Method

```mermaid
flowchart LR
    CAM["Front camera<br/>(rectified RGB)"] --> VLM["Qwen3.5-2B INT4<br/>TensorRT Edge-LLM"]
    INSTR["'go to the trash bin'"] --> VLM
    VLM -- "3×3 cell" --> GATE["Region gate"]
    LIDAR["Livox Mid-360"] --> LIO["FAST-LIO2"]
    LIO -- "registered scan" --> GATE
    LIO -- "odometry" --> EGO
    LIO -- "registered scan" --> EGO
    TF["MIRA calibration TFs"] --> GATE
    GATE -- "/vln/goal" --> EGO["EGO-Planner<br/>(lidar map)"]
    EGO -- "/vln/pos_cmd" --> OUT["PositionCommand"]
```

1. **Coarse grid grounding.** A Qwen3.5-2B model quantized to INT4 receives the rectified front image and the instruction. It returns one of nine regions of a 3×3 grid with a confidence, or `NONE` if the object is not visible. The grid exists only in the prompt and is not drawn on the image. As in the paper, the model is queried at 0.5 Hz, and each answer keeps the timestamp of the image it saw.
2. **Goal from lidar.** The paper took the median depth of the selected cell from the RGB-D camera. Here the registered lidar scan closest to the image timestamp is projected into the camera through MIRA's calibration TFs and the rectified intrinsics. Where several points land on one pixel, the nearest one is kept, so a wall behind the object cannot win. The median of the remaining points in the cell gives the 3D target. The goal is placed a standoff distance short of the target, at the current flight altitude.
3. **Safety gate.** As in the paper, a goal is published only after three consecutive answers select the same cell above the confidence threshold. One goal stays active until the planner reports `reached`, `rejected` or `failed`. The gate holds instead of guessing when the answer is stale, when calibration or TF is missing, or when the cell has too few lidar points.
4. **3D planning.** EGO-Planner's B-spline optimizer and A* search plan a dynamically feasible trajectory. The map is built from the lidar instead of a depth image: each ray clears free space and unknown space counts as occupied. The planner rejects goals on occupied or unknown cells, replans when new obstacles cut the path, and stops the command stream when lidar or odometry goes stale. Its output is `quadrotor_msgs/PositionCommand` in the `odom` frame.

## Repository layout

| Path | Contents |
|---|---|
| `mira_vln/` | VLM region inference, lidar projection gate, launch files and configuration (MIT) |
| `mira_vln_ego/` | EGO-Planner core with a lidar occupancy map (GPL-3.0) |
| `media/` | Flight video from the paper |

The packages build as an overlay on MIRA's onboard ROS 2 workspace, which provides the sensor drivers, FAST-LIO2, the calibration TFs and `quadrotor_msgs`. None of MIRA's existing flight nodes subscribe to the VLN topics.

## Requirements

- Jetson Orin (sm_87) with Ubuntu 22.04 and ROS 2 Humble
- MIRA's onboard workspace, built, with `livox_ros_driver2`, `fast_lio`, `lio_bringup`, `camera_publisher` and `quadrotor_msgs`
- Micro XRCE-DDS Agent 2.4.3, which reads the Pixhawk IMU used by FAST-LIO2
- A [TensorRT Edge-LLM](https://github.com/NVIDIA/TensorRT-Edge-LLM) build, plus Qwen3.5-2B INT4 language and visual engines built on the same device

## Build

`$MIRA_WS` is the path of MIRA's onboard workspace.

1. Create an overlay workspace with this repository:

   ```bash
   mkdir -p ~/vln_ws/src && cd ~/vln_ws/src
   git clone https://github.com/marcotayar/VLNontheFly_SSC0967.git
   ```

2. Build it on top of MIRA's workspace, with the VLM node enabled:

   ```bash
   cd ~/vln_ws
   source /opt/ros/humble/setup.bash && source $MIRA_WS/install/setup.bash
   colcon build --cmake-args \
     -DMIRA_VLN_BUILD_INFERENCE=ON \
     -DEDGELLM_SOURCE_DIR=/path/to/TensorRT-Edge-LLM \
     -DEDGELLM_BUILD_DIR=/path/to/TensorRT-Edge-LLM/build \
     -DTRT_PACKAGE_DIR=/path/to/TensorRT
   ```

   Without `-DMIRA_VLN_BUILD_INFERENCE=ON`, only the gate and the planner are built.

## Run

Source the overlay in every terminal:

```bash
source /opt/ros/humble/setup.bash && source $MIRA_WS/install/setup.bash && source ~/vln_ws/install/setup.bash
```

1. Start the Pixhawk bridge:

   ```bash
   MicroXRCEAgent serial --dev /dev/ttyTHS1 -b 921600
   ```

2. Start the lidar driver and the lidar TFs:

   ```bash
   ros2 launch lio_bringup sensors.launch.py
   ```

3. Start FAST-LIO2:

   ```bash
   ros2 launch lio_bringup lio.launch.py
   ```

4. Start the front camera and its TFs:

   ```bash
   ros2 launch camera_publisher front_camera.launch.py
   ```

5. Start VLN with the target object:

   ```bash
   ros2 launch mira_vln vln.launch.py target_object:='trash bin' \
     engine_dir:=/path/to/engines/llm \
     multimodal_engine_dir:=/path/to/engines/visual \
     plugin_path:=/path/to/libNvInfer_edgellm_plugin.so
   ```

`ros2 launch mira_vln lidar_planner.launch.py` starts only the planner.

## Interfaces

| Topic | Type | Content |
|---|---|---|
| `/region_inference/result` | `std_msgs/String` | VLM answer as JSON: grid cell, confidence and source image timestamp |
| `/region_gate/status` | `std_msgs/String` | Reason a goal was held, such as `insufficient_lidar_support` or `no_confident_region` |
| `/vln/goal` | `geometry_msgs/PoseStamped` | 3D goal in `odom` |
| `/vln/goal_status` | `std_msgs/String` | `accepted`, `reached`, `rejected:<reason>` or `failed:<reason>` |
| `/vln/pos_cmd` | `quadrotor_msgs/PositionCommand` | Trajectory setpoints in `odom` |

Parameters are in `mira_vln/config/`: `inference.yaml`, `region_gate.yaml` and `lidar_planner.yaml`.

## Control

In this project, `/vln/pos_cmd` is not sent to the flight controller. The stack is evaluated with the drone held by hand and the propellers removed. For flight, the commands are meant to reach PX4 offboard through MIRA's PositionCommand-to-PX4 converter in local-FLU mode.

## Paper results

15 onboard flights in a controlled indoor volume, five per referent, all computation onboard a Jetson Orin NX:

| Referent | Success rate | Goal error (cm) | Tracking error (cm) |
|---|---|---|---|
| Trash bin | 1.00 | 0.00 | 34.96 |
| Chair | 0.80 | 10.07 | 26.13 |
| Fire extinguisher | 0.80 | 7.08 | 37.64 |
| **Overall** | **0.87** | **5.72** | **32.91** |

- **VLM latency:** median 0.79 s per query (95th percentile 0.88 s), enough for the 0.5 Hz query rate.
- **Grid choice:** the 3×3 grid gave a valid goal in every logged frame with lower jitter than 5×5. A single pixel gave valid depth in only about 15% of frames.
- **Clutter:** in 6 additional flights with obstacles, 3 reached the target collision-free, 1 avoided the obstacles but stopped just outside the success radius, and in 2 the safety layer never released a goal, so the drone did not move.

<video src="media/VLN.mp4" controls width="100%"></video>

## Citation

```bibtex
@inproceedings{tayar2026vlnonthefly,
  title     = {{VLN} on the Fly: An Onboard Vision-Language Navigation Stack for Aerial Robots},
  author    = {Tayar, Marco S. and Tommaselli, Felipe and Capezzuto, Gianluca and
               Saraiva, Pedro Antonio Rabelo and de Freitas, Pedro H. V. and Kido, Lucas and
               Sonego, Guilherme and Godoy, Ricardo V. and Becker, Marcelo},
  booktitle = {International Micro Air Vehicle Conference (IMAV)},
  year      = {2026}
}
```

MIRA: L. K. de Oliveira, F. A. G. Tommaselli, J. A. Marsicano, M. S. Tayar, P. A. R. Saraiva, R. V. Godoy and M. Becker, *MIRA: A Modular Open-Source Micro-UAV for Indoor Research*, 2026.

## Acknowledgments

Builds on [EGO-Planner](https://github.com/ZJU-FAST-Lab/ego-planner-swarm), [FAST-LIO2](https://github.com/hku-mars/FAST_LIO), [Qwen](https://github.com/QwenLM), [TensorRT Edge-LLM](https://github.com/NVIDIA/TensorRT-Edge-LLM) and [PX4](https://px4.io). Supported in part by the São Paulo Research Foundation (FAPESP), grants #2025/20858-7 and #2025/22381-3; the Conselho Nacional de Desenvolvimento Científico e Tecnológico (CNPq), grant 308092/2020-1; and Petrobras, using resources from the R&D clause of the ANP, in partnership with the University of São Paulo and FAFQ.
