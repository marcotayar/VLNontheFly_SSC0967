# Seat response sampling and structured-output pilot

All approaches use the three existing TartanAir seat frames, `Qwen/Qwen3.5-2B` revision `15852e8c16360a2fea060d615a32b45270f8a8fc`, desktop Transformers and bitsandbytes NF4 on an RTX A2000, not the repository's Jetson TensorRT engine. The repository's sampling request is temperature 0.5, top-p 0.9, top-k 40, 48 tokens. The existing gate accepts confidence >= 0.5 and requires three consecutive same-cell decisions; no gate or safety settings were changed.

| Approach | Valid responses / 3 | Cells when valid | Inference time | Three same-cell votes? |
|---|---:|---|---|---|
| Original prompt, greedy baseline | 0 | none | 7.85–8.41 s | no |
| Original prompt, sampling seeds 42–44 | 0 | none | 8.05–9.24 s | no |
| Original prompt, sampling seeds 123–125 | 0 | none | 7.98–8.09 s | no |
| Stronger prompt, greedy | 1 | MIDDLE-LEFT, then invalid, invalid | 7.66–8.59 s | no |
| Stronger prompt, sampling seeds 42–44 | 2 | TOP-LEFT, MIDDLE-LEFT, invalid | 8.05–8.46 s | no |
| Original prompt with experimental constrained JSON, sampling seeds 42–44 | 3 | BOTTOM-LEFT, MIDDLE-LEFT, TOP-LEFT | 19.23 s first call; 9.08–9.28 s next | no |

Each sampled call reset its own seed as listed. The original prompt and seed sequences used the same visual examples, but the implementation remains a different inference backend and NF4 quantization, so matching decoding parameters is not a reproduction of TensorRT. All nine unconstrained sampled outputs and the three constrained outputs are stored in `ablation/results/seat-sampling-probe.jsonl` and `ablation/results/seat-schema-probe.jsonl`; the earlier greedy stronger prompt is `ablation/results/seat-prompt-probe.jsonl`. The old baseline is `ablation/results/replay-sequences-2b-int4.jsonl`.

The original prompt produced fenced JSON lacking confidence in every sampled seat response. The stricter prompt improved schema compliance in this tiny sample, but the model still omitted confidence in one response and used Markdown fences in another, despite an instruction against them. The modified local parser accepts complete fenced JSON; the original repository parser does not. This is a formatting incompatibility of these desktop outputs, not proof that the Jetson runtime behaves the same way.

The constrained prototype limits generation to a trie of complete JSON outputs with the nine regions or NONE and confidence values 0.0–1.0 in increments of 0.1; NONE is limited to 0.0. This guarantees only the prototype's narrow output format when generation reaches completion. It changes the model's output distribution, constrains the numerical values, and is not integrated with TensorRT or the ROS gate. It did not produce three consistent regions. Its three confidences were all 0.9; these numbers are model-generated and are not calibrated probabilities or evidence of correctness.

Against the simulated class masks, the constrained prototype's selected grid cells contained respectively 93.8%, 6.2% and 0.0% of visible seat-class pixels. The stricter sampled prompt's valid outputs contained 0.0% and 6.2% respectively. Masks can include multiple instances; these are descriptive mask-coverage values, not official accuracy. The original sampling outputs cannot be scored as valid decisions because they omit confidence.

All test inferences exceeded the gate's 3-second freshness limit, even before input acquisition and transport. The first constrained call includes cold initialization; these single-pass, shared-GPU measurements are not a controlled performance benchmark. No new replay, flight or planner success was generated. The prior replay retimestamped precomputed outputs for downstream diagnostics, and must not be described as a real-time run.

For paper reproduction, first determine whether the actual Jetson/TensorRT engine, prompt and sampled settings generate well-formed, temporally stable responses with genuine confidence and acceptable end-to-end latency on target sequences. If Jetson is unavailable, label the desktop inference explicitly and validate grounding and planning separately; don't fabricate confidence or replay timestamps as live timing. Choose a structured-output backend only after assessing support and impact on region choice and confidence calibration. Use representative and manually reviewed samples, check three-vote stability and mask-based grounding, then run ablations on the same protocol. The repository's lidar MIRA adaptation is itself different from the paper's RGB-D/OptiTrack setup.

Run `replay/sampling_probe.py` and `replay/schema_probe.py` in the existing `vln-ablation:local` Docker image with GPU access and the existing model cache. Output paths use exclusive create to preserve previous results.
