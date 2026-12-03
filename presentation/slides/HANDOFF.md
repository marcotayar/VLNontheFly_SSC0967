# Slides handoff — 2026-12-03

**State:** user requested removal of two reduction tutorials, useful appendix material in main, then an ACTUAL rejection occupancy map. All implemented in the SAME Google deck and local bundle. Reduction tutorial removal/paper captions committed415e6c3. Occupancy integration is the latest presentation commit. No experiments pending.
**Map:** slide16/p12 now shows actual GridMap slice from NEW isolated P003frame25/MIDDLE-LEFT repeat, data/mujoco/living-map-snapshot. Diagnostic commit3b6d369, enlarged-marker plot5f72de6. Snapshot captured in goal callback at z1.2 (slice[1.1,1.3)m),0.2m cells,4x4m view. Start[0,0,1.2] is free; goal[-.7613586,1.2346355,1.2] has free evidence-1, age0, inflation7, reason1→rejected before trajectory. Surface point is omitted (different height).
All57,600 voxel reasons and start/goal indices independently checked. Frozen raw gzip CSV+metadata+log in presentation/slides/occupancy/; image/SVG in assets/rejected-goal-occupancy.*; hash/key data in evidence.json. New repeat, not original recovered map. Partial reconstruction artifacts remain; no physical obstacle/collision-safety claim. Dump I/O affects timing.

**Google:** https://docs.google.com/presentation/d/19wsqt8cw_0M2i1Xeps5nVfL5FPzKUU5cRW9_Ni1HRao/edit
English, Portuguese notes, Arial, blue/white. **19 continuous slides, no appendix,705s planned speech** (~12min+transitions). Paper/theory1–8; dataset9; metric/examples10–12; table13; Pareto14–15; simulation16; live latency17; conclusions18; references19.
The paper section includes grid3x3, backprojection, supervisor/EGO-Planner/RAPTOR, onboard flights and planned-vs-flown results. Explicit captions now explain modularity, median depth and fixed-altitude/external-pose/no-spatial-memory limits.
Final QA: native Google PDF exported/rendered19pages to ignored data/slides-google-v6/; zero structural checker issues; order and all notes match local deck; complete contact sheets and slide16 inspected. Source syntax and frozen CSV SHA256 checked. Map figure has enlarged triangle/X markers and native legend.

**Implementation reference (no dedicated technique slides now):**

- 2B/4B = separate pretrained checkpoints; B means billions of parameters, not pruning/distillation.
- FP16 baseline; INT8 = bitsandbytes LLM.int8 mixed precision, FP16 outlier path.
- NF4 = 4-bit nonuniform codebook weight storage, per-block scale, FP16 compute. No fine-tuning/QAT; quantize on load.
- Pruning20/50 = per-matrix magnitude threshold ONLY language_model.layers linear weights. Dense FP16 tensors stay same size, no retraining/sparse kernels. Percentages are not whole-VLM fractions. Quantization module scope differs; don't claim audited vision conversion.
- No dedicated technique slides. Results table13 identifies pruning as FP16; graphs14–15 retained.

**Files:** presentation/slides/{build_deck.py,render_bundle.py,export_google_updates.py,deck.json,speaker-notes.md,evidence.json,results.csv,README.md,google-slides.json,validation.json}; generated PPTX (~46 MB), PDF, index.html, assets, previews and two contact sheets.
Build:
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/build_deck.py
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/render_bundle.py
Exporter --techniques exports result table; --rejection exports right side of slide16 to ignored data/slides-google-v4/ (not automatic synchronization). sys_os_* works; exec_command fails bwrap. Paper cached /tmp/vln-slides-paper.pdf.

**Git:** tartanair-replay-ablation. Earlier slides88edcbe, paper revision4252da8. New revision is latest commit touching presentation/slides. Stage only presentation/slides/. Author via git -c user.name='Matheus Hipólito Carvalho' -c user.email='102363489+MHC-CodeSmith@users.noreply.github.com'. No trailers. Never commit unrelated PRIVATE docs/FELIPE_AUDIO_TRANSCRIPTION.md. No push requested.

**Evidence limits:** paper13/15open flights,0.79sJetsonTensorRT; clutter6attempts but Table5 FOURexecutedruns, means goal9.75cm/tracking17.6cm,36.3cm mean of per-runp90s.
Our67caseproxy = surface() point to nearest GT class BEFORE standoff/planning, not flight. 4BFP16=64%,8.9s,8.67GiB;INT4=60%,8.6s,3.50GiB; no equivalence claim. Latency12cases/config, ONE warmup/config, shared workstation. Full snapshot in evidence/README. DatasetGIFs show offline geometry; simulation has scripted cell, simplified sphere, experimental yaw and partial noncolliding reconstruction. Metrics lane judges evidence sufficient for course.

**Google IDs, in order:** p1,p2,p3,p18,vln_projection_v2,vln_motion_v2,p4,vln_clutter_v2,p5,p6,p7,p8,p9,p10,p11,p12,p13,p14,p15.
API traps: read normalized element.size before absolute scaling; outline.outlineFill.solidFill; empty new notes cannot deleteText ALL. image_uris supports one local image path/call. Signed thumbnail URLs stay ignored. Read fresh deck before edits to preserve user's changes.
