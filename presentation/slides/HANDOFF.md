# Slides handoff — 2026-12-03

**State:** technique explanation slides removed at user's request; table/results retained. Useful former appendix content remains in main slides1–8. Added explicit modularity rationale, median-depth rationale and paper limits (fixed altitude/external pose/no spatial memory) to existing slides3,5,7. Same Google deck and local sources synchronized. User subsequently asked for an ACTUAL occupancy-map figure; this is active and delegated to simulation lane below.
**Active occupancy-map work:** asked lane59d8a4571d534e39ab0c2e71a4dd1ab7 via duet (topic User requests actual occupancy-map figure for rejection) to reproduce P003frame25/MIDDLE-LEFT with diagnostic-only actual GridMap snapshot at goal height1.2. Original voxel state was not retained. Mark any new figure as new execution of same case. Need start/goal/free/unknown/obstacle/inflated states, exact run logs/metadata; no fabricated occupancy. Lane owns sim/planner edits, we own presentation/slides. No thresholds relaxed or hardware.
**Rejection:** card currently on slide16/p12. Verified living-map-reason/planner.log start_reason0 clear, goal_reason1 inflated; surface≠approach goal. Distorted still removed. Card is factual log summary, not map. New figure should replace card when validated.

**Google:** https://docs.google.com/presentation/d/19wsqt8cw_0M2i1Xeps5nVfL5FPzKUU5cRW9_Ni1HRao/edit
English, Portuguese notes, Arial, blue/white. **19 continuous slides, no appendix,705s planned speech** (~12min+transitions). Paper/theory=1–8; dataset9; metric/examples10–12; table13; Pareto14–15; simulation16; live latency17; conclusions18; references19.
Native PDF exported/rendered (19pages) using skill helper with manually materialized file_uri download in ignored data/slides-google-v5/. Full source/checker: zero structural issues. New caption previews checked. Final occupancy-map change still needs fresh QA and commit.

**Implementation reference (no dedicated technique slides now):**

- 2B/4B = separate pretrained checkpoints; B means billions of parameters, not pruning/distillation.
- FP16 baseline; INT8 = bitsandbytes LLM.int8 mixed precision, FP16 outlier path.
- NF4 = 4-bit nonuniform codebook weight storage, per-block scale, FP16 compute. No fine-tuning/QAT; quantize on load.
- Pruning20/50 = per-matrix magnitude threshold ONLY language_model.layers linear weights. Dense FP16 tensors stay same size, no retraining/sparse kernels. Percentages are not whole-VLM fractions. Quantization module scope differs; don't claim audited vision conversion.
- Slides13/14 use original toy examples, not measured weights. Table now labels pruning as FP16.

**Files:** presentation/slides/{build_deck.py,render_bundle.py,export_google_updates.py,deck.json,speaker-notes.md,evidence.json,results.csv,README.md,google-slides.json,validation.json}; generated PPTX (~47 MB), PDF, index.html, assets, previews and two contact sheets.
Build:
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/build_deck.py
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/render_bundle.py
Exporter --techniques writes batches in ignored data/slides-google-v3/ (not automatic synchronization). sys_os_* works; exec_command fails bwrap. Paper cached /tmp/vln-slides-paper.pdf.

**Git:** tartanair-replay-ablation. Earlier slides88edcbe, paper revision4252da8. New revision is latest commit touching presentation/slides. Stage only presentation/slides/. Author via git -c user.name='Matheus Hipólito Carvalho' -c user.email='102363489+MHC-CodeSmith@users.noreply.github.com'. No trailers. Never commit unrelated PRIVATE docs/FELIPE_AUDIO_TRANSCRIPTION.md. No push requested.

**Evidence limits:** paper13/15open flights,0.79sJetsonTensorRT; clutter6attempts but Table5 FOURexecutedruns, means goal9.75cm/tracking17.6cm,36.3cm mean of per-runp90s.
Our67caseproxy = surface() point to nearest GT class BEFORE standoff/planning, not flight. 4BFP16=64%,8.9s,8.67GiB;INT4=60%,8.6s,3.50GiB; no equivalence claim. Latency12cases/config, ONE warmup/config, shared workstation. Full snapshot in evidence/README. DatasetGIFs show offline geometry; simulation has scripted cell, simplified sphere, experimental yaw and partial noncolliding reconstruction. Metrics lane judges evidence sufficient for course.

**Google IDs, in order:** p1,p2,p3,p18,vln_projection_v2,vln_motion_v2,p4,vln_clutter_v2,p5,p6,p7,p8,p9,p10,p11,p12,p13,p14,p15.
API traps: read normalized element.size before absolute scaling; outline.outlineFill.solidFill; empty new notes cannot deleteText ALL. image_uris supports one local image path/call. Signed thumbnail URLs stay ignored. Read fresh deck before edits to preserve user's changes.
