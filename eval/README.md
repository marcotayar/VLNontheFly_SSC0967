# Waypoint metric (presentation)

One question per case: **if the drone trusted the VLM's answer, how far from the object would the gate send it?**

## Method

1. The VLM answers one of the nine 3×3 cells (same prompt, parser and confidence ≥ 0.5 as the ROS gate).
2. The cell becomes a 3D target with the unchanged `mira_vln/scripts/projection.surface`: median-depth visible point in the cell, 0.25–4 m, ≥ 5 pixels (`region_gate.yaml`). The point cloud is the TartanAir ground-truth depth of that frame (640×640, f = 320).
3. **Waypoint error** = distance from that target to the nearest 3D point of the requested semantic class (TartanAir ground-truth segmentation).
4. **SR@1 m** = fraction of cases with error ≤ 1 m. Rejected answers, `NONE`, low confidence or a cell with no valid depth count as failures. The 95% interval is Wilson's. SR@0.5 m and SR@2 m are reported too.

Baselines with the same projection and no VLM: **Always CENTER**, **Random cell** (expectation over the nine cells) and **Oracle cell** (the cell with the smallest error, i.e. the ceiling for any 3×3 answer).

Data: the 67 TartanAir V2 pilot cases (`data/tartanair/pilot/manifest.jsonl`; ArchVizTinyHouseDay + AmericanDiner, 18 object classes), 8 configurations (Qwen3.5 2B/4B; FP16, bitsandbytes INT8/NF4, 20%/50% magnitude pruning), greedy, 1 warmup, 1 repeat, RTX A2000. Ten configurations in the final table: Felipe Tommaselli's list (Qwen 2B, Qwen 4B, pruning, light quantization INT8, hard quantization INT4) applied to 4B, plus the same reductions on 2B.

**Latency** in the table/Pareto comes from a controlled re-run (`eval/run_latency.sh`): the 10 configurations back to back on GPU 1 only, the same 12 cases (`ablation/results/study-waypoints/latency/manifest.jsonl`), 1 warmup + 1 measurement, no other jobs of ours running (machine load 8–17 from the lab's robot stack, recorded in `latency/status.log`). Per-configuration spread is small (e.g. 4B FP16 8.80–9.00 s). The 67-case timings were discarded for latency because they overlapped CPU jobs (same 2B model and tokens: 0.34 vs 0.47 s/token). Pruning zeros dense weights, so it saves neither memory nor time; with 50% pruning the model produces nothing valid and generates up to the 48-token limit.

## Paired significance (same 67 cases, exact McNemar on SR@1 m)

`data/waypoint-eval/paired-tests.json`. 4B FP16 vs INT4 p = 0.45 (5 cases only FP16 hits, 2 only INT4), vs INT8 p = 0.38, vs 20% pruning p = 0.69: **the reductions do not lose significantly**. 4B FP16 vs 2B FP16 p = 0.0003 (21 vs 3) and 4B INT4 vs 2B FP16 p = 0.003: **4B is significantly better**. 67 cases detect large differences only; "no significant difference" is not proof of equivalence.

## Felipe Tommaselli's metric (path in the cell)

His suggestion (audio 2026-12-02 09:42/09:43): project the recorded future path into the current image and score 1 if it falls in the chosen cell. `eval/path_in_cell.py` projects the camera positions T+1…T+10 (1 s) into the image at T, using the same pose convention as `presentation/render_reference_paths.py`; the score is 1 when the accepted cell contains ≥ 1 projected position. Last column of `technique-table.md`.

- Only **22/67** cases have the future path visible in the image (in the others the camera moves sideways/turns; 2–3 s horizons give 26/67).
- Result: 2B FP16, 4B FP16, 4B INT8 and 4B INT4 all at **27%**; always CENTER 36%, random 17%, oracle 100% (by definition). **It does not discriminate between models**, unlike SR@1 m (2B 37% vs 4B 64%).
- Reason: the TartanAir trajectory is not conditioned on the instruction (the camera was not flying to the requested object), so the metric measures agreement with arbitrary motion. That's why the main metric is the distance to the GT object; this one stays as a documented secondary comparison.

## Reproduce

```bash
eval/run_ablation.sh 0 & eval/run_ablation.sh 1 & wait  # 8 configs x 67 cases, one lane per GPU
eval/run_4b_pruning.sh                            # 4B pruning 20/50% (GPU 1)
eval/run_latency.sh                               # controlled latency (GPU 1, 12 cases)
python3 eval/path_in_cell.py                       # -> path-in-cell.json (CPU)
python3 eval/waypoint_metrics.py                  # -> data/waypoint-eval/waypoint-table.md, .json
python3 eval/plot_waypoints.py                    # -> waypoint-sr1m.png/svg, waypoint-pareto.png/svg
python3 eval/render_waypoint_examples.py 4b-int4  # -> examples-4b-int4.png
python3 eval/make_clips.py && eval/run_clips.sh   # -> clips/<clip>/4b-int4.mp4, waypoint-videos-4b-int4.mp4
```

Outputs for the slides (all in `data/waypoint-eval/`, ignored by Git):

| Requested item | File |
|---|---|
| Table: reduction technique × computational cost × metric | `technique-table.md` / `.csv` (deltas against the same model in FP16) |
| Pareto front | `waypoint-pareto-clean.png` (SR@1 m × latency), `waypoint-pareto-vram-clean.png` (SR@1 m × VRAM) |
| Bars with baselines | `waypoint-sr1m-clean.png` (same order as the table) |
| Qualitative examples | `examples-4b-int4.png`, `examples-4b-fp16.png` (top row hits, bottom row misses) |
| Videos with the path projected onto the camera | `waypoint-videos-4b-int4.mp4` (3 clips, 18 s) and `clips/<clip>/4b-int4.mp4`; `oracle.mp4` = best cell, for comparison |

## Figure key (`*-clean`, no text; explain it on the slide)

Visual standard: Arial, no text in the media, nothing overlapping, blue palette. Every figure has a `-clean` version (numeric ticks only) and a labelled reference version (same name without `-clean`), in PNG and SVG.

- Y axis: waypoint success within 1 m (%). Pareto X axis: median latency per request (s) or peak GPU memory (GiB).
- Colour = model: dark blue 4B, light blue 2B. Shape = technique: circle FP16 (no reduction), triangle INT8 (light quantization), diamond INT4 NF4 (hard quantization), square 20% pruning, X 50% pruning.
- Filled marker + light blue line = Pareto front (nobody is better on both axes); hollow marker = dominated.
- Solid grey line = oracle cell (3×3 grid ceiling, 88%); dashed grey line = random cell (29%).
- Bars: same colours and same order as `technique-table.md`; whiskers = 95% Wilson interval.

## Videos

Three stretches of 60 consecutive frames (10 Hz, 6 s) where the camera approaches the object: diner/seat (P005 260–319), house/fridge (P002 16–75), house/bed (P001 46–105). **The VLM (4B INT4) answers every frame**, and each frame shows the waypoint and path that the gate would generate from that answer:

- light fill/outline = ground-truth object (segmentation);
- white dot = 3D point that `surface()` extracts from the chosen cell;
- thick blue line on the floor = the drone's ground track: level flight toward the point, stopping `standoff_m` = 0.8 m short (the repeated 1.5 m steps end there); blue marker = stopping point at flight height;
- no path = the gate would reject the answer (NONE, confidence < 0.5, empty cell).

The camera follows the dataset's recorded trajectory, not the commands; the path is what the gate *would command* at that instant, not a flown or tracked trajectory, and not the planner's B-spline. Per-frame error and the clip's SR@1 m are in `clips/<clip>/4b-int4-frames.json`. The floor height is estimated per clip (1st percentile of the depth's world height).

In `examples-*.png`: light outline = object, shaded cell = VLM answer, filled blue dot = waypoint sent, white ring = waypoint from the best cell. The top row shows hits and the bottom row misses. The panels have no text.

## What it is and is not

- It measures the **perception → waypoint** step of the paper's pipeline (VLM cell + depth projection) in metres, offline, with ground truth. It does not measure flight, planning or tracking: the planner and the closed loop are not evaluated here.
- Latency is desktop Hugging Face/bitsandbytes on a shared RTX A2000, not Jetson TensorRT. Every request is above the gate's 3 s freshness limit, so live operation remains open.
- The labels are semantic classes: if there are two instances, the nearest one counts. The cases were sampled automatically and were not reviewed by hand. 67 cases, one run: use the intervals and don't over-read differences of a few points.
