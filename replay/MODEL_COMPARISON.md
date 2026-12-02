# Original-prompt sampling: model and precision pilot

This compares Qwen3.5-2B FP16 and Qwen3.5-4B bitsandbytes NF4 on the same three TartanAir fridge frames and three seat frames, using the repository's original text prompt, max 48 tokens and sampling settings (temperature 0.5, top-p 0.9, top-k 40). Each frame was run once, with seed 42 plus the frame number. The local workstation uses Transformers on an RTX A2000, not the Jetson TensorRT engine. The first frame of each model is cold and no timing comparison is controlled for shared GPU load.

| Model | Fridge: valid responses, regions | Seat: valid responses, regions | Time per request |
|---|---|---|---|
| 2B FP16 | 3/3; TOP-LEFT each time | 1/3; MIDDLE-RIGHT for valid frame | 8.12–9.79 s |
| 4B NF4 | 3/3; BOTTOM-LEFT each time | 3/3; BOTTOM-LEFT each time | 9.06–10.26 s |

Validity uses the **modified** local gate parser, which accepts fenced JSON and numeric confidence strings. Every 4B answer used Markdown fencing; the original GitHub parser rejected fences, and one fridge confidence was also a string. Therefore none of these raw 4B responses would be accepted by the unmodified parser. This is a material behavior difference, not proof that the Jetson model emits the same format.

For the 4B seat sequence, the chosen cell covers 93.8%, 93.8% and 93.7% of the visible seat semantic-class mask. For the fridge sequence, it covers 26.9%, 31.5% and 34.7% of the class mask. The 2B FP16 valid seat prediction covered 0.0% of the class mask. These masks can contain multiple object instances; coverage is not an official accuracy or navigation-success metric. Three frames from each of two scenes cannot establish that 4B is generally better.

We injected the three independent 4B seat answers into the repository's real ROS gate and planner in an isolated offline container with explicitly reset timestamps. The gate selected points on the seat class in 3/3 frames, published one goal after three votes, and the planner accepted it. The planner subsequently stopped with `failed:stale_lidar_or_odom` when input ended; it did not reach the goal. The desktop inference itself took over nine seconds per frame, so all responses fail the true 3-second freshness requirement. The reset timestamps are only for downstream diagnostics. Cloud points came from sampled front-camera depth and simulated poses, not real lidar or calibrated vehicle sensors. The generated video is `data/replay/results/AmericanDiner-4b-sampled/camera_overlay.mp4`; raw results and logs are under that folder. These files are local and ignored by Git.

For the earlier 2B NF4 sampling, strict-prompt and constrained-JSON alternatives, see `SAMPLING_FINDINGS.md`. Constrained JSON changes the distribution, does not calibrate confidence and did not yield three same-cell votes. Further work needs representative sequences, independent ground truth review, original target-hardware inference when available, real end-to-end timestamps and more than one seed before using results as an ablation conclusion.

Reproduce with `replay/model_precision_probe.py` in `vln-ablation:local` and the saved six-frame manifest, followed by `replay/ros_replay.py AmericanDiner AmericanDiner-4b-sampled /workspace/ablation/results/replay-sample-4b-int4.jsonl` in the isolated ROS container; `python3 replay/render.py AmericanDiner-4b-sampled` creates the video. See `README.md` and `REPRODUCIBILITY.md` for container commands and data requirements.
