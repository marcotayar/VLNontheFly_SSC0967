# Data and artifacts

The code and reports are tracked; downloaded dataset archives, model caches, credentials, manifests prepared under `data/`, result JSONL, and dataset-derived images or videos are intentionally not committed. The replay and review scripts expect local artifacts at the paths documented in `replay/README.md` and `review/` reports. Obtain the datasets from their official sources and follow their access and license conditions; AerialVG requires the user's own authorized access. The local `explora/m2-vlm:0.1.0` base image is required for the existing ablation Dockerfile, so building on another machine also requires that base or a documented compatible replacement.

These files do not establish an end-to-end paper reproduction: the local ROS image excludes Jetson inference, replay answers are retimestamped for downstream diagnostics, and synthetic front-depth clouds differ from the target lidar. See the replay report before interpreting results.
