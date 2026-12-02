# Oracle-mask grounding experiment

This is a paired, offline test on the same eight TartanAir cases and existing Qwen3.5-4B FP16 answers used in `VALIDATION.md`. It uses the archived simulated RGB, depth and camera poses. It does not change the production ROS gate or rerun the model. AerialVG was not tested because this pilot lacks aligned depth and camera poses for those images.

The baseline calls the gate's `surface()` on all depth points in the predicted cell. The experiment filters those points using the dataset's **ground-truth semantic class mask** before calling the same `surface()` and `approach()` functions with the same 0.25–4 m depth range, minimum five pixels, 0.8 m standoff and 1.5 m maximum step. It holds when the predicted cell contains fewer than 128 mask pixels or less than 10% of the full class mask, or when usable depth is insufficient. The 10% and 128-pixel thresholds are exploratory and are the same heuristic used to derive the provisional grid labels; this is not an independent validation of that heuristic. Class masks can combine multiple objects and are an oracle unavailable to the deployed system.

| Sample | Original selected point on class mask? | Oracle-mask outcome |
|---|---|---|
| lamp | no | on mask; candidate calculated |
| painting | no | hold: insufficient overlap |
| plant | no | on mask; candidate calculated |
| fridge | no | on mask; candidate calculated |
| coffee pot | no | hold: insufficient overlap |
| seat P005 | yes | on mask; candidate calculated |
| gumball machine | no | hold: no mask overlap |
| seat P003 | yes | on mask; candidate calculated |

The baseline selected an on-mask surface in **2/8** cases. With the oracle-mask filter and overlap rule, **5/8** cases produced a candidate, all five selected on-mask points, and **3/8** held. The on-mask outcome is enforced by the oracle filter; it demonstrates the mechanism, not real detector accuracy. The original gate calculated seven candidate goals, including candidates based on off-mask surfaces. A hold is not automatically a success: the painting and coffee-pot masks partly cross the chosen cell, and the conservative threshold may reject a viable target.

`oracle-mask-images.jpg`: green tint is the complete target-class mask, red outline is the predicted cell, yellow cross is the baseline-selected surface, blue cross is the oracle-selected surface. `oracle-mask-map.png` shows both selected surfaces and candidate points in an ENU, single-frame, depth-derived point cloud. Numerical data and exact counts are in `oracle-mask-results.json`. Because goals use horizontal standoff from the camera center and preserve the assumed body altitude, neither on-mask surface selection nor a candidate point establishes collision clearance, reachability or goal coherence; some marked targets are ceilings, furniture or walls. A real occupancy map, footprint, actual body-camera extrinsics, 3D clearance and planner checks are needed.

The pose-to-image checks in `VALIDATION.md` support the dataset alignment on these frames. They do not validate ROS TF or physical sensor alignment. All original VLM results exceeded the configured three-second age limit, and this experiment bypasses freshness, consensus, TF, lidar sampling and planner delivery. It is not an end-to-end test or a real-time demonstration. A useful next comparison must replace oracle masks with independently generated instance-aware detections/segmentations, include missing and incorrect detections, measure added latency, and run the actual gate and planner against synchronized data and an independently checked occupancy map.

Reproduce from the repository root with `python3 review/test_mask_grounding.py`. Outputs are deterministic for the local sample archives and existing prediction results.
