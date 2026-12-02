# GPU grounding ablations

This is an offline dataset runner for the workstation, not the Jetson TensorRT or ROS inference node. It follows the repository's grid prompt and 48-token limit, but uses deterministic greedy decoding and Hugging Face Transformers with bitsandbytes. Its FP16, NF4 weight-only and LLM.int8 configurations are distinct from the paper's TensorRT INT4 engine. Compare them with each other on the same GPU, not directly with the paper's Jetson timings.

The image is built from `explora/m2-vlm:0.1.0`, which was already present on this machine (PyTorch 2.9.1+cu128, Transformers 5.23.0). The build requires that local base image; archive it or replace it with a versioned public equivalent before moving to another machine.

```bash
docker build -f ablation/Dockerfile -t vln-ablation:local .
./ablation/run.sh --manifest ablation/example/manifest.jsonl --output ablation/results/example-int4.jsonl --precision int4
./ablation/run.sh --manifest ablation/example/manifest.jsonl --output ablation/results/example-fp16.jsonl --precision fp16
./ablation/run.sh --manifest ablation/example/manifest.jsonl --output ablation/results/example-int8.jsonl --precision int8
./ablation/run.sh --manifest ablation/example/manifest.jsonl --output ablation/results/example-4b-int4.jsonl --model Qwen/Qwen3.5-4B --precision int4
```

First use downloads public model weights to `~/.cache/vln-ablation`; allow several GB per model. GPU 0 is the default; set `VLN_GPUS=device=1` to select the other GPU. The machine is shared: check free VRAM and avoid interpreting timings under competing load as Jetson performance. Results refuse to overwrite existing files. Set `--repeats`, `--warmup`, and `--revision` explicitly for a study and preserve the output metadata and exact manifest; model load time is separate from warmed inference. `total_seconds` includes preprocessing and generation, not disk decoding of the manifest or initial model load; GPU memory is peak PyTorch allocated memory, not device-wide usage. No TTFT or energy measurement is implemented.

A JSONL manifest contains one object per case, with `id`, an image path relative to the manifest, `target`, and optionally `expected_regions`, e.g.:

```json
{"id":"case-1", "image":"images/1.jpg", "target":"red chair", "expected_regions":["MIDDLE-LEFT"]}
```

Use independently annotated labels and unique scene splits. `expected_regions` supports ambiguous cases; invalid responses count as incorrect. The included frame and single hand-labelled object are only a smoke test, not a benchmark. Any inference exceptions are logged as errors, not ignored; inspect them and include them in failure rates. A proper evaluation needs a curated dataset, absent-target examples, repeated trials and aggregate statistics. `docs/ABLATIONS.md` describes a study design. The runner does not implement pruning or connect commands to the aircraft.

Summarize one or more result files with `python3 ablation/summarize.py ablation/results/*.jsonl`. Latency statistics include successful measurements only; the error and invalid counts show excluded or malformed runs. Report sample counts and avoid drawing conclusions from the single smoke example.

To run the 2B FP16/INT8/INT4 and 4B INT4 matrix sequentially on the same manifest: `VLN_REPEATS=3 ./ablation/matrix.sh ablation/example/manifest.jsonl pilot-01`. Choose a fresh run name each time. The example matrix is for infrastructure testing; replace the manifest with a labeled dataset in the repository workspace for a study. The image and manifest paths must be under the mounted repository. The current backend warns that optimized Qwen recurrent kernels are missing and uses slower reference kernels; record this when reporting measurements.

The initial `smoke-fp16.jsonl` and `smoke-int4.jsonl` were generated before the example annotation was expanded to include the adjacent cell; do not compare their accuracy to later files. Run the matrix again with one fixed manifest for paired results.

Dataset acquisition, preparation, limitations and AerialVG access instructions are in [datasets/README.md](datasets/README.md).

The matched pilot study runs `./ablation/study.sh` across a fixed combined 16-case manifest (eight TartanAir and eight AerialVG, the latter resized to 640 pixels). Model revisions are pinned. It compares 2B and 4B in FP16, bitsandbytes INT8 and NF4 INT4, and 2B FP16 with 20% and 50% per-layer magnitude pruning in language transformer linear layers. Pruning is applied in memory, without retraining, and zeros are retained in dense matrices. The measured zero count includes pre-existing zeros and tied magnitudes, so it can be slightly above the target; this method does not produce sparse-kernel acceleration or smaller dense allocations. The vision encoder, embeddings, language output head and non-linear weights are untouched. Pruning and quantization are independent configurations, not a combined ablation.

Results and logs live in `ablation/results/study-20261201/`, with per-dataset summaries from `python3 ablation/study_report.py`. Check `status.log` and each row's errors before interpreting summaries. Existing outputs are not overwritten or resumed; select a fresh output directory in the script for a new run. Timing includes processing and generation after a warmup, and is affected by other workloads on the shared GPU and slow reference kernels. The 16 automatic labels include uncertain examples, ambiguous references and no absence cases; they are infrastructure pilots, not human-verified benchmark labels or official AerialVG results. Each single pass is deterministic; no statistical inference or Jetson latency claim is justified.

For the gate-corrected rerun, `VLN_STUDY_DIR=ablation/results/study-gate-freshness ./ablation/study.sh`. `parser_accepted` checks the actual shared ROS decision function with a synthetic valid timestamp and configured confidence threshold; `parser_and_age_lower_bound` additionally requires preprocessing plus generation to be at most three seconds. It is only a necessary condition for a fresh live result, not evidence that the ROS node received synchronized inputs or a goal was published. The original report and outputs use the old parser and must not be mixed with the corrected rerun. The workstation is `hipolito-Precision-5860-Tower`, detected as a physical host (no VM detected), using Docker and NVIDIA GPUs.

An experimental `ablation/Dockerfile.optimized` image includes Flash Linear Attention and a CUDA 12.8 / PyTorch 2.9 causal-conv1d wheel. An isolated test on GPU 1 explicitly pre-imported the FLA kernels, with two warmups and three measurements of the same example. Its median was 10.71 s, still above the gate's 3 s age limit. This test ran while the main study used GPU 0, so it is exploratory and not a controlled speed comparison. The study image and its reference results remain unchanged.
