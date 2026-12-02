# Real detector grounding test

This experiment runs [Grounding DINO Tiny](https://huggingface.co/IDEA-Research/grounding-dino-tiny), a text-conditioned object detector, on the same eight TartanAir images and previously recorded Qwen3.5-4B FP16 predicted grid cells as the baseline and oracle-mask tests. It uses actual model predictions, not dataset masks, to choose detector boxes and candidate surfaces. Model revision: `a2bb814dd30d776dcf7e30523b00659f4f141c71`; box score threshold 0.30 and text threshold 0.25. Prompts were the existing target phrases. Detector execution used GPU 1 (RTX A2000 12 GB). `detector-predictions.json` preserves all boxes, scores and per-image elapsed times.

For each image, select the highest-scoring detected box whose intersection with the VLM-selected cell covers at least 128 pixels and 10% of that box. Filter the depth-derived points to the selected box, then run the existing `surface()` and `approach()` with the previous gate settings. No matching box or insufficient depth means hold. The box is not a segmentation mask: it can contain background or other objects. The TartanAir semantic mask is used only afterwards to assess the chosen pixel. Target-class labels are not instance-specific and can have annotation limitations.

| Sample | Detector plus cell outcome | Selected pixel on dataset target-class mask? |
|---|---|---|
| lamp | candidate | no |
| painting | hold: no sufficiently overlapping box | — |
| plant | candidate | yes |
| fridge | candidate | yes |
| coffee pot | hold: no sufficiently overlapping box | — |
| seat P005 | hold: no sufficiently overlapping box | — |
| gumball machine | hold: no sufficiently overlapping box | — |
| seat P003 | candidate | yes |

**Four candidate points** were calculated and **four cases held**. Three of the four selected surface pixels fell on the target-class mask; the lamp point did not. The original whole-cell method selected a point on the mask in 2/8 cases and calculated seven candidates; the oracle class-mask experiment selected five on-mask points and held three. These are counts on a small, non-independent pilot, not detector or navigation accuracy. A hold does not establish the detector missed the object: a detected box may not overlap the VLM-selected cell sufficiently, as can be checked in `detector-predictions.json`.

`detector-box-images.jpg` marks the original selected point in yellow, detector-selected point in blue, selected detector box in cyan, VLM cell in red, and dataset target-class mask in green. `detector-box-map.png` plots both candidates and selected surfaces on a single-frame depth-derived cloud; green points there are the target-class ground truth and are **not used for selection**. Inspect the actual images: a box can cover background and an on-class pixel does not establish a safe waypoint.

The detector took about 0.33–0.36 seconds per image after an initial 1.27-second call in this single run, including preprocessing, inference and postprocessing, with no controlled load or repeated benchmark. Model load is excluded. This is added to the prior VLM inference; those runs already exceeded the live gate's 3-second freshness limit. Neither the detector timing nor any candidate demonstrates real-time operation.

This was an offline replay using simulated depth and camera poses, assuming the camera center as the body origin. It does not use actual lidar sampling or the ROS occupancy map, collision checking, consensus, timestamp checks, planner or flight control. No clearance or physical reachability was established. A real segmentation/instance mask could reduce box-background contamination but must itself be evaluated, including additional latency and wrong/missing detections.

Reproduce detector inference with the local `vln-ablation:local` image and the cache as in `run_detector.py`, then run `python3 review/test_detector_grounding.py` on the host. The detector's pinned configuration requires a compatibility conversion of integer-valued float fields for the installed Transformers version; the script does this without changing weights. Outputs are `detector-predictions.json` and `detector-box-results.json` plus the visualizations.
