# Replay evaluation: recomputed results

The evaluation script recomputes each image-cell mask coverage and selected surface's semantic-class hit directly from local masks and recorded geometry, checks they match the replay records, and exports both per-frame CSV and JSON under `data/replay/results/evaluation/`. It also reports gate and planner event counts, valid response counts, and measured offline inference latency. Run it with `python3 replay/evaluate_replays.py` after generating the replay data documented in `README.md` and `LONGER_VIDEO.md`.

| Replay | Valid decisions / frames | Target-class mask fraction in selected cell, mean | Selected points on class / scored | Gate goals | Planner events |
|---|---:|---:|---:|---:|---|
| Fridge, 2B NF4 | 3/3 | 29.9% | 2/3 | 1 | 1 accepted; 1 stale-input failure |
| Seat, 2B NF4 | 0/3 | not scored | 0/0 | 0 | no goal; 3 gate holds |
| Seat, 4B NF4, short | 3/3 | 93.8% | 3/3 | 1 | 1 accepted; 1 stale-input failure |
| Seat, 4B NF4, ten frames | 10/10 | 92.8% | 5/10 | 3 | 3 accepted; 3 stale-input failures |

The short 4B seat frames overlap the ten-frame sequence; do not add the counts or treat them as independent. Mean cell coverage is the fraction of the whole semantic class mask inside the selected grid cell, not IoU, object detection accuracy or navigation success. Target class masks may combine instances. A point on that mask does not establish safe waypoint clearance, reachability or instruction correctness.

All responses used retimestamped offline predictions to exercise the gate; no actual inference met the three-second freshness threshold. Inputs were simulated camera depth converted to a point cloud and simulated poses, not a real lidar or calibrated vehicle. ROS parser tests and isolated gate integration tests passed (7 tests); the planner did not demonstrate goal completion. These counts are a tiny demonstration, not an ablation conclusion or faithful Jetson timing.

The evaluation data and videos are local and ignored by Git. Raw per-frame logs, the exact model revisions and generation settings, sample reproducibility and further constraints are described in `README.md`, `LONGER_VIDEO.md` and `MODEL_COMPARISON.md`.
