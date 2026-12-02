# Ablation study protocol

The reference baseline is Qwen3.5-2B INT4, 3×3 region output, the same prompt and three-prediction gate. The paper reports 0.79 s median and 0.88 s p95 total inference on Jetson Orin NX; these are published reference numbers, not measurements of this container. The repository uses LiDAR and FAST-LIO rather than the paper's RGB-D and OptiTrack, so report results separately.

## Experiments

Use the same fixed, held-out scenes, instructions, image resolution, prompt, output limit and generation settings for all variants. Record exact model and engine revisions, hardware, clocks, software versions and random seeds. First compare the 2B model in its reference INT4 configuration with a higher-precision version of the same model, then other supported quantization levels, changing one factor at a time. Compare 2B and 4B at matched precision, then investigate pruning at explicitly recorded sparsity and method, with the same inference backend when feasible. Label unsupported or out-of-memory configurations instead of silently substituting settings. Pruning may degrade spatial grounding, but that is a hypothesis, not an established result.

For each variant measure:

1. **Grounding accuracy:** proportion of visible targets whose predicted cell intersects an independently annotated target mask, and exact match where a single ground-truth cell is well defined. Report ambiguity and per-scene results.
2. **Absent-target behavior:** precision and recall for `NONE`, plus malformed-output and timeout rates. Count invalid answers in end-to-end success; do not discard them.
3. **Calibration:** reliability diagram, Brier score and optionally AUROC for confidence predicting a correct answer. AUROC requires both correct and incorrect cases and a meaningful confidence score; it is not a spatial accuracy metric.
4. **Latency:** cold start separately; warm-up then report sample count, median, p95 and maximum for whole request and, if instrumented, time to first token. Synchronize GPU measurements and include preprocessing; separately measure consensus-to-goal delay and missed 0.5 Hz deadlines.
5. **Resources and downstream behavior:** peak GPU memory, power/energy where measured, goal acceptance, valid LiDAR projection, gate hold reasons and planner success. Compare on the same recorded sensor data and calibration; include failures and uncertainty intervals clustered by scene.

Use repeated runs or deterministic decoding, paired comparisons across scenes, and confidence intervals. Avoid interpreting precision, model size, hardware or runtime changes as a single-factor ablation when they change together. Measure the final configuration on the Jetson under representative load; workstation timings are exploratory only.

## Data and validation

NaviTrace provides first-person images, model-generated semantic masks and human annotated navigation paths, not verified object-instance masks or aligned depth in its published schema. Its human paths address a different task from target-object grounding and require an explicit adapter and validated labels. Do not report its segmentation masks as human object ground truth or call a path comparison human alignment without defining and validating the mapping. Create or select suitable labeled visible/absent object cases, and keep train/calibration/test scenes separate.

The included flight video is qualitative validation of the original flown system; it does not establish quantitative performance of a new model, quantization, LiDAR integration, or this container. Run a separate recorded-data evaluation and, if available, a controlled hardware validation before making those claims.
