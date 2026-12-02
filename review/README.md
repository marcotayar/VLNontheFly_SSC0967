# Visual review: first pass

This review uses **existing** 4B FP16 predictions from `ablation/results/study-gate-freshness/4b-fp16.jsonl`; it did not rerun inference. It addresses Felipe's requested checks, and is intended for the team to inspect rather than a claim of a validated flight system.

## Grid predictions

- `tartanair-4b-fp16-review.jpg`: red outline = predicted cell; green tint = TartanAir semantic-class mask. Each row is an image and its target. This is a class mask, not necessarily a single target instance.
- `aerialvg-4b-fp16-review.jpg`: red outline = predicted cell; green rectangle = supplied AerialVG target box, scaled to the resized image. The prompt used the target phrase without full caption context. Small objects are hard to inspect in the contact sheet; open the underlying full-resolution image if needed.
- White lines mark the grid. The displayed provisional match is the existing heuristic, not a human judgment. For example, the TartanAir painting's top-left prediction touches some green mask pixels, but is scored false because that cell fails the threshold; the coffee-pot and gumball-machine predictions visibly select cells away from the larger marked areas. On the aerial bus case, the target box is centered but the prediction is top-center. Review the overlays before making any accuracy claim.

Recreate with `python3 review/render_pilot.py`.

## Offline geometry and recorded trajectories

`tartanair-offline-geometry.png` contains top-down plots for the eight TartanAir samples: a single-frame dense depth-derived cloud, selected surface point, computed candidate goal, and the next 30 recorded camera positions where available. `tartanair-offline-geometry.json` records numerical outputs. Recreate with `python3 review/render_geometry.py`.

This is a **diagnostic offline replay**, not the actual ROS local map or a published waypoint: it calls the repository's `surface` and `approach` functions using the 4B predicted cell, dense ground-truth depth, the dataset camera pose, and the default gate depth/standoff parameters. It assumes the camera center is the vehicle origin and converts optical coordinates via forward-right-down body coordinates and NED pose to ENU. These frame conventions and alignment require independent validation. It bypasses real lidar sampling, time freshness, three-vote consensus, TF, ROS transport, planner, collision checking and vehicle control. A geometry result is not evidence that the live gate would publish it, and it is not evidence that the goal is safe or coherent. AerialVG's selected still-image boxes do not provide the synchronized depth/pose needed for this geometry replay.

The script checks that the number and order of images and pose rows match for each trajectory. The gates' two geometry functions produced seven candidate points and one hold for the eight samples. The existing predictions are all slower than the live freshness limit, so these candidate points do **not** represent live gate outputs. The plots require human inspection alongside the corresponding RGB images. The recorded future trajectory was not collected for these object-target commands; disagreement with it alone does not demonstrate a wrong waypoint. A top-down view can hide height, occlusions and obstacles.

## Available ground truth and metrics

The current TartanAir RGB archives already contain `pose_lcam_front.txt` in each trajectory, a correction to any implication that poses were absent. Matching depth archives and class masks are also locally available. The [dataset authors' modality documentation](https://github.com/castacks/tartanairpy/blob/main/docs/modalities.rst) describes synchronized depth, class masks, NED camera poses, 640×640 images and pinhole intrinsics. No human navigation-goal labels for these object instructions have been established. AerialVG provides referring-expression boxes; box/grid overlap is a grounding proxy, not navigation success or the official benchmark score.

Potential measurements after checking geometry and annotation alignment include object-mask/box overlap with selected grid cell, visible future camera position coverage by a cell, and distance or direction to a specified reference waypoint. A future-trajectory metric is only meaningful if the recorded trajectory represents the same navigation objective, and if projection, occlusion, temporal horizon and frame convention are defined. None of these measurements establishes collision-free flight by itself.

## Optimization audit

`ablation/Dockerfile.optimized` adds Flash Linear Attention and causal-conv1d to a separate experimental image. The actual eight-variant study calls `ablation/run.sh`, which uses `vln-ablation:local`, not the optimized image. The separate optimized smoke run reported a 10.71 s median for only three repeated measurements of one example while the study used the other GPU; this is not a controlled speedup result and did not meet the 3 s freshness requirement. Felipe's screenshot expresses concern but doesn't specify a technical defect, so the cause of that concern should not be invented. This optimization was an exploratory detour, not needed to perform the visual checks.
