# Detector plus real segmentation test

The eight original TartanAir cases and previously recorded 4B FP16 grid predictions were reused. Grounding DINO Tiny's previously selected detector boxes prompt [Segment Anything (SAM) ViT-Base](https://huggingface.co/facebook/sam-vit-base), revision `70c1a07f894ebb5b307fd9eaaee97b9dfc16068f`. SAM was run on GPU 1 and chose its candidate with the highest predicted IoU; no SAM score threshold was imposed. No dataset semantic mask was provided to either model or used to select a point.

For each accepted detector box, the test intersects the predicted SAM mask, detector box and VLM cell; it then feeds aligned dataset depth points within this intersection into the same `surface()` and `approach()` functions and gate geometric limits used by the previous experiments. Cases with no detector box passing the existing cell-overlap policy hold without a SAM invocation. The semantic class masks are used afterwards for evaluation only; they are category-level, not single-object instance labels.

| Sample | Outcome | Selected point on target class mask? |
|---|---|---|
| lamp | candidate | yes |
| painting | hold: no detector box accepted | — |
| plant | candidate | yes |
| fridge | candidate | yes |
| coffee pot | hold: no detector box accepted | — |
| seat P005 | hold: no detector box accepted | — |
| gumball machine | hold: no detector box accepted | — |
| seat P003 | candidate | yes |

The detector-plus-box test produced four candidates, three on the dataset class mask. **Detector plus SAM also produced four candidates, all four on the class mask**, including the lamp case; the other four held at the detector step. The original whole-cell method produced seven candidates and selected an on-class point in two of eight cases. This is a descriptive comparison on eight samples, not evidence of general accuracy, safe waypoint generation, or detector performance on missing targets.

For the four SAM masks, the fraction of predicted mask pixels overlapping the dataset target class was 0.815 (lamp), 0.420 (plant), 1.000 (fridge), and 0.852 (seat). Class-level IoUs were respectively 0.102, 0.382, 0.911 and 0.497. These compare an instance prompted by one box against all pixels in a class mask, potentially including other instances; low IoU is not necessarily incorrect segmentation. The 0.420 plant precision shows that choosing an on-class point does not mean the complete predicted mask is accurate. Metrics should be independently checked against instance-level annotations.

See `segmentation-images.jpg` (green = dataset class, translucent blue = SAM prediction, cyan = detector box, red = VLM-selected cell, yellow = original selected point, blue cross = segmentation-selected point), `segmentation-map.png` for single-frame depth-derived geometry, `segmentation-predictions.json` for raw SAM scores and timing, and `segmentation-results.json` for numerical geometry. `sam_masks/` contains predicted binary masks. The generated local map shows target-class depth points in green only for evaluation; they are not model input.

SAM processing took 0.784 s for its first case and 0.442–0.444 s for the remaining three, excluding model loading, in one uncontrolled run. These times add to detector processing and VLM inference, which previously exceeded the 3-second freshness window. They are not controlled latency benchmarks.

The test uses simulated depth and poses, a single-camera cloud, and assumes camera center equals body origin. It bypasses the actual ROS local map, lidar sampling, vehicle extrinsics, timestamps, consensus, collision checking and planner. The candidate points are not validated ROS outputs or proven reachable, safe, or appropriate for the requested object. Four samples were not segmented because of upstream detector/cell rejection; SAM cannot repair those failures in this configuration. Segmentation also cannot by itself establish traversable space or collision clearance.

Reproduce by running `review/run_segmentation.py` inside `vln-ablation:local` with GPU 1, `/workspace` bound to the repository and `/cache` bound to the existing Hugging Face cache, after completing the detector test. Then run `python3 review/test_segmentation_grounding.py` from the repository root. No production gate or planner code was changed.
