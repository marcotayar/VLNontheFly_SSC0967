# Project setup and ablation work report

This report records the work completed on this machine for VLN on the Fly, the experiments run, the issues encountered, and what remains before a flight demonstration or a defensible study. It describes a pilot, not a completed flight validation or a final research result.

## Objective and environment

The requested goal was to make the repository runnable, set up containers and datasets, and investigate model size, quantization, pruning, and latency, with flight video eventually serving as evidence that the system works. The reference paper is https://arxiv.org/pdf/2609.20191.

- Repository: https://github.com/marcotayar/VLNontheFly_SSC0967, cloned at `/home/hipolito/VLNontheFly_SSC0967`, initial checkout `639a55d`.
- Host: `hipolito-Precision-5860-Tower`, Ubuntu 24.04, with two NVIDIA RTX A2000 12 GB GPUs. No virtualization was detected; work was performed on the host using Docker, rather than inside a detected VM.
- Work and results are local in this repository and its ignored data directories. Changes have not been committed as part of this report.
- The repository is a lidar-based MIRA adaptation; it is not an exact reproduction of the paper's flown RGB-D/OptiTrack pipeline. Its native C++ inference depends on Jetson-specific TensorRT Edge-LLM components.

## ROS container and tests

A ROS Humble Docker setup was added in `docker/`, using a pinned upstream `quadrotor_msgs` dependency. The image was built as `vln-on-the-fly:humble`, with the gate and planner enabled and the Jetson-specific inference component disabled. The gate and planner were built and smoke-tested, and the relevant colcon tests ran. One upstream planner build warning concerns `getMeanVel` having no return statement.

The existing named container `vln-on-the-fly` retains the earlier image. `vln-on-the-fly-gate-fixed` was created from the rebuilt image after the gate fix below; it is stopped. The workstation ablation runner uses a separate Docker image. See `docker/README.md` for the container setup.

## Offline ablation environment

A separate GPU-enabled runner was added under `ablation/` and built as `vln-ablation:local`. It uses PyTorch, Hugging Face Transformers and bitsandbytes, with the repository's grid-based prompt, greedy generation and a 48-token output limit. Qwen3.5 2B and 4B model weights were downloaded to `~/.cache/vln-ablation`, with revisions pinned in the study.

The Dockerfile depends on the pre-existing local image `explora/m2-vlm:0.1.0`; another machine needs that image or a suitable replacement. The runner is an offline workstation implementation: its bitsandbytes INT8 and NF4 INT4 configurations are not the paper's TensorRT INT4 engine, and it is not a live ROS inference bridge. It records generated outputs, errors, parsing and timing checks, latency, peak PyTorch-allocated GPU memory, configuration and model metadata. It does not measure time to first token or energy consumption.

## Datasets

Hugging Face browser authentication was completed by the user. AerialVG data was subsequently downloaded using that access; credentials are not included in this report.

- **TartanAir V2:** RGB, depth and semantic archives for `ArchVizTinyHouseDay` and `AmericanDiner`, `Data_easy`, `lcam_front` were obtained. Preparation produced 67 pilot cases with automatically derived, unreviewed semantic-class labels. Depth was downloaded but not used by the image inference runner.
- **AerialVG:** validation annotations and 12 sampled images were obtained, yielding 25 provisional box-to-grid cases. An eight-image smoke subset was resized to a maximum dimension of 640 pixels. Some referring phrases can be ambiguous without full relational context; the grid conversion is not the official dataset metric.
- The matched comparison used 16 cases: eight TartanAir and eight AerialVG, in `data/combined/pilot/manifest.jsonl`. There are no absent-target cases. The automatic labels have not been independently reviewed and these small samples cannot support statistical conclusions or official benchmark claims.

Raw data and pilot manifests are under the ignored `data/` directory. Preparation scripts and further details are in `ablation/datasets/` and its README.

## First experiment and gate issue

An initial eight-configuration study was run and saved under `ablation/results/study-20261201/`. Investigation found that the offline evaluator had stripped Markdown fences from generated JSON while the ROS gate required strict JSON. In that first study, none of the 16 raw responses per variant was accepted by the original gate. Consequently, the initial evaluator's parsing outcomes must not be mixed with the corrected rerun.

The gate parser in `mira_vln/scripts/projection.py` was fixed to accept one complete JSON object, optionally enclosed in a complete Markdown fence, and finite numeric confidence strings. It also maps `MIDDLE-CENTER` to `CENTER` while rejecting invalid or multiple objects, duplicate keys, out-of-range confidence and invalid regions. The existing confidence threshold, timestamp, calibration, point-cloud, TF, consensus and goal checks remain in force. The offline runner was changed to use the same gate decision logic; its freshness check is only an optimistic lower bound based on processing and generation time.

Five parser unit tests passed. Isolated ROS tests verified rejection of stale or uncalibrated input and, separately, a synthetic synchronized three-vote case producing one goal with fabricated calibration, point clouds and TF. No aircraft or real sensors were connected, and the synthetic goal is not flight validation.

## Corrected ablation pilot

The corrected study is in `ablation/results/study-gate-freshness/`, with per-run outputs, logs, status and `REPORT.md`. All eight configurations completed 16 cases each, for 128 measured requests, without execution exceptions. Latencies below include preprocessing and generation, not model loading. Peak memory is PyTorch-allocated GPU memory, not total device usage.

| Configuration | TartanAir matches / 8 | AerialVG matches / 8 | Gate parser accepted / 16 | Median latency TartanAir / AerialVG (s) | Peak allocated VRAM (GiB) |
|---|---:|---:|---:|---:|---:|
| 2B FP16 | 3 | 1 | 15 | 10.79 / 7.55 | 4.24 |
| 2B INT8 | 5 | 1 | 15 | 12.93 / 9.14 | 2.66 |
| 2B INT4 | 3 | 3 | 14 | 10.80 / 6.72 | 1.97 |
| 2B, 20% pruning, FP16 | 5 | 1 | 14 | 10.75 / 6.14 | 4.24 |
| 2B, 50% pruning, FP16 | 0 | 0 | 0 | 11.25 / 6.97 | 4.24 |
| 4B FP16 | 5 | 3 | 16 | 11.80 / 7.53 | 8.67 |
| 4B INT8 | 5 | 4 | 16 | 15.47 / 11.18 | 5.06 |
| 4B INT4 | 5 | 3 | 16 | 11.68 / 7.38 | 3.50 |

Matches are against provisional grid labels, not independently validated ground truth. Parser acceptance includes the gate's confidence threshold and a synthetic valid timestamp; it does not establish live sensor synchronization or successful navigation.

Pruning was applied in memory as per-layer unstructured magnitude pruning to language transformer linear layers, without retraining. Zeros remain in dense matrices, so the implementation does not provide sparse-kernel acceleration or reduce dense allocation; the vision encoder was not pruned. The 20% and 50% configurations are FP16, not combined pruning-and-quantization experiments. The 50% variant produced no parser-accepted response in this small pilot.

Every one of the 128 measured requests exceeded the gate's three-second result-age limit even before acquisition, queueing and transport; the minimum was 5.33 seconds. Therefore zero requests satisfied both parser acceptance and the optimistic age lower bound. The current workstation inference path cannot yet supply fresh results to the unchanged live gate. Measurements were made with reference kernels on a shared GPU and should not be presented as Jetson results.

## Optimization attempt and remaining work

An experimental `vln-ablation:optimized` image was built with Flash Linear Attention and causal-conv1d. A separate GPU 1 smoke test, after two warmups, had a 10.71-second median across three measurements of one example. It overlapped the main study on GPU 0, so it was not a controlled comparison and did not solve the freshness problem.

To complete the original objective, the team still needs a sufficiently fast inference path and a live ROS inference bridge, followed by tests with real synchronized camera, point cloud and TF data and the intended hardware. A flight demonstration and video have not been produced. A research-grade ablation also needs independently reviewed labels, representative scene splits, absent-target examples, more samples and repeats, controlled hardware/load, and appropriate uncertainty reporting. Jetson or other target-device latency, pruning-plus-quantization combinations, energy and time-to-first-token measurements remain untested.

For reproducibility and commands, see `docker/README.md`, `ablation/README.md`, `ablation/datasets/README.md`, `docs/ABLATIONS.md`, and the corrected study report and raw files. Some earlier README prose reflects stages before later pruning and gate work; use this report and the corrected study report for the final pilot state.
