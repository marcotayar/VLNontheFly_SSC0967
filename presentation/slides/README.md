# VLN on the Fly course presentation

[Open the editable Google Slides presentation](https://docs.google.com/presentation/d/19wsqt8cw_0M2i1Xeps5nVfL5FPzKUU5cRW9_Ni1HRao/edit).

English slides with Portuguese speaker notes. The presentation is one continuous sequence of 19 slides, with approximately 12 minutes of planned speech plus transitions within the 10–15 minute slot. The opening explains the paper: architecture, 3×3-grid choice, pinhole backprojection, safety supervision, EGO-Planner, RAPTOR and published flight/tracking results. There is no appendix section; the full experimental table and secondary analyses remain in the project files.

## Open or present

- VLN_on_the_Fly_SSC0967.pptx: editable local deck, with four embedded animated GIFs.
- VLN_on_the_Fly_SSC0967.pdf: static handout; animations appear as still images.
- index.html: offline browser presentation. Open it locally; arrow keys navigate, F toggles fullscreen and N shows speaker notes. The browser version plays the corresponding local MP4 files.
- speaker-notes.md: speaking script, timings, definitions and limits.
- contact-sheet-01-10.jpg / contact-sheet-11-19.jpg: visual review of the whole deck.
- google-slides.json: canonical Google Slides link. No additional sharing grants were added.

Arial, white backgrounds and blue accents follow the supplied KAN presentation. Newly produced media are free of explanatory text; slide labels remain editable. Original scientific figures keep their published labels and colours.

## Evidence and interpretation

evidence.json and results.csv freeze the results used in this version. assets-manifest.json records file hashes.

The primary metric is the distance from the point returned by projection.surface() to the nearest 3D point of the requested semantic class, using TartanAir GT depth and segmentation. It is evaluated **before** goal standoff, per-goal distance limiting, temporal consensus and planning. It is an offline perception-to-target measure, not flight success.

The main study has 67 cases from two environments and 18 semantic classes, ten configurations, greedy decoding and one measured prediction per case/configuration. The cases were sampled automatically, were not all independently reviewed, can share scenes/classes, and include no absent-target evaluation. Wilson intervals and exploratory paired tests do not establish equivalence or broad generalization.

Latency is preprocessing plus generation on an RTX A2000, excluding model loading: one warmup request per configuration, then the same 12 measured cases, sequentially on GPU 1. Other laboratory processes remained active. Peak VRAM is PyTorch allocated memory, not total device memory. These are not Jetson TensorRT measurements.

The three dataset clips each contain 60 consecutive observations at 10 Hz; inference ran offline. Their blue lines illustrate approach directions to the 0.8 m standoff and ignore the real gate's 1.5 m per-goal cap. They are not the planner's spline or executed trajectories. Their floor height is estimated per clip. The 180 video frames are separate from the 67-case quantitative evaluation.

Slide16 contrasts the accepted scripted simulation with a separate MIDDLE-LEFT **repeat** that captured the planner's actual occupancy slice before rejection. The map covers4×4m at z in[1.1,1.3)m, resolution0.2m. Triangle=start; X=goal. Native labels identify free, unknown, inflated non-occupied and positive occupied-evidence cells. The surface point at another altitude is omitted. The goal voxel has recent free evidence-1 but inflation count7, so the map query returns blocked; start is clear. No trajectory was generated in this case.

The raw57,600-voxel CSV is compressed in occupancy/slice.csv.gz, with metadata.json, planner.log and provenance in occupancy/README.md. evidence.json records its hash and key cells. Diagnostic code is commit3b6d369 and the larger-marker plot is5f72de6. This is a new isolated repeat with unchanged safety settings, not recovered state from the earlier rejection run. Synchronous dump I/O affects timing; do not use the run as a planner latency benchmark.

The accepted case uses an incomplete textured reconstruction, a force-controlled spherical body and an experimental simulation yaw controller. The camera rerender interpolates55recorded poses; intermediate images are synthetic. No VLM runs and scene collisions are not validated. The map can reflect reconstruction artifacts: it does not establish a physical obstacle, sofa inaccessibility, quadrotor flight or collision safety.

The recorded-future-path score is a secondary analysis over 22/67 cases with a visible path. The dataset motion was not collected to follow the requested object, so it addresses a different question from object grounding. Equal scores in this sample do not prove that the metric cannot distinguish other models or tasks.

## What each reduction changes

The presentation keeps the results table (slide 13) and Pareto charts (slides 14–15). The two dedicated quantization/pruning explanation slides were removed at the user's request. Implementation details remain here for reference.

| Comparison | Actual intervention |
| --- | --- |
| 2B vs 4B | Separate pretrained Qwen3.5 checkpoints; B denotes billions of parameters. The 2B model was not obtained by pruning or distilling the 4B model in this study. |
| FP16 | Reference load in 16-bit floating point. |
| INT8 | bitsandbytes LLM.int8 conversion at load; scaled 8-bit representation with a higher-precision outlier path. |
| INT4 (NF4) | 4-bit nonuniform codebook weight storage with per-block scales; FP16 compute. This is not integer-only 4-bit execution. |
| Pruning 20% / 50% | Per-matrix magnitude threshold in language-block linear weights only. Zeroed weights remain in dense FP16 tensors, with no retraining or sparse kernels. |

Quantization and pruning have different module scopes. Quantization converts backend-supported linear modules subject to its default exclusions; pruning explicitly matches language_model.layers.*. We did not audit the converted vision modules individually. No QAT, fine-tuning or distillation was performed. Lower weight precision does not imply the same proportional reduction in total GPU allocation or latency.

Implementation: ablation/run.py. Technical reference: [Transformers bitsandbytes documentation](https://huggingface.co/docs/transformers/en/quantization/bitsandbytes). Teaching references supplied by the user: [Model optimization](https://docs.google.com/presentation/d/1laHMh8fu6JSrjFmdq74LtsYsofcezrukkTSRL6jGac8/edit), [Performance metrics](https://docs.google.com/presentation/d/1qHYxpplOe8cjy5mUbzS9xwJKqtOOdnfiDLu38ekeP6c/edit), [NN optimizations](https://docs.google.com/presentation/d/13r7OH6s7UdZLCmmMhQXW3KfuRic4G0Un-3vcNX7FNuM/edit). Their text and screenshots are not bundled.

## Coordination and sufficiency

The metrics lane reviewed the figures, table, case examples and notes against raw outputs and judged the material sufficient for the course. The revised structure brings the 3×3 analysis into slide 4 and adds geometry/planning theory and the paper’s planned-versus-flown Figure 5/Table 5. All are in the main sequence. A subsequent paper review made modularity rationale (slide3), median-depth rationale (slide5) and fixed-altitude/external-pose/no-spatial-memory limits (slide7) explicit on screen. Two factual note corrections were incorporated: warmup is per configuration; the geometric video overlay is not the capped sequence of planner goals. A supplied turning render was integrated into the simulation slide and synchronized with Google Slides. The rejection map was generated with the simulation lane, and all57,600 CSV reasons plus start/goal indices were independently checked against the recorded evidence/inflation values. It reproduces the same goal and rejection reason.

The metrics lane checked the intervention descriptions against the runner and result metadata. Removing the explanatory slides does not change the experiments or results.

No further ablation runs are required to support the bounded offline claims shown here. Demonstrating a live VLM stack would require a sufficiently fast inference path with genuine capture timestamps and validated downstream integration. Broader accuracy claims would require reviewed, diverse held-out cases and absent-target tests. Flight and collision-safety claims require representative dynamics, geometry and control validation. These are separate future objectives, not prerequisites for presenting the existing offline study.

The private WhatsApp audio transcripts and screenshots are not included in this presentation bundle.

## Sources

- Tayar et al., *VLN on the Fly: An Onboard Vision-Language Navigation Stack for Aerial Robots*, IMAV 2026, [arXiv:2609.20191v2](https://arxiv.org/pdf/2609.20191). Slides 1–8 reuse the original figures or project-page images with attribution.
- [Official project page](https://vln-on-the-fly.github.io/): task examples and experimental-setup images.
- [TartanAir](https://tartanair.org/): RGB, GT depth, semantic classes and recorded poses used in the local experiments. Dataset-derived media illustrate the evaluation.
- Repository experiment method: eval/README.md, eval/waypoint_metrics.py, eval/path_in_cell.py.
- Simulation method: simulation/mujoco/README.md and the referenced local run records.
- Style reference: [the supplied KAN presentation](https://docs.google.com/presentation/d/1Zn-tM6JSHB19FF0OjUVY7qCYzGgQgoXdRYlQ388p8UM/edit).

## Rebuild

Building the deck uses only the committed assets and evidence snapshot; it launches no model or simulator.

    python3 -m venv /tmp/vln-slides
    /tmp/vln-slides/bin/pip install -r presentation/slides/requirements.txt
    /tmp/vln-slides/bin/python presentation/slides/build_deck.py
    /tmp/vln-slides/bin/python presentation/slides/render_bundle.py

The rendering command also needs LibreOffice. Install a genuine Arial font locally for rendering; font files are not bundled. The source PPTX explicitly selects Arial. The generated PDF was checked for Arial and all editable shapes were checked for canvas bounds.

prepare_assets.py is the optional collection step when the original ignored experimental data are present. It also needs OpenCV, FFmpeg and network access for the cited paper/project images. It reads existing results and rerenders/resizes their media; it does not rerun inference or simulation. Do not overwrite the frozen snapshot unintentionally when changing experiment results.

Google Slides is an editable external copy: rerunning the local scripts does not automatically overwrite edits made there. After a deliberate content update, synchronize the affected text/media and review a fresh Google slide thumbnail. The native import was checked for all 19 slides and notes, and for preservation of the embedded GIF animations.
