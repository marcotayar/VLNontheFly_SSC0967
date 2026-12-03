# Slides handoff — 2026-12-03

**State:** completed technique explanation (commit a5a6225) AND rejection-example clarification. Same Google deck updated; local sources/PPTX/PDF/browser synchronized. No new runs. Await user review.
**Latest user concern:** rejection still looked strange. Verified living-map-reason/planner.log: start_blocked=0, goal_blocked=1, start_reason=0, goal_reason=1; grid_map.cpp maps1 to inflated obstacle. Blue dot was selected surface, NOT goal; distorted reconstruction cannot explain the map visually. Replaced right-hand still on slide18/p12 with native logged-status card: start clear, goal inflated, no trajectory. Label now Rejected before planning; separate MIDDLE-LEFT test. Do not claim physical obstruction/sofa inaccessibility; artifacts can cause rejection. Evidence snapshot includes raw check and provenance. --rejection exporter writes only right card to ignored data/slides-google-v4/, preserving left GIF.

**Google:** https://docs.google.com/presentation/d/19wsqt8cw_0M2i1Xeps5nVfL5FPzKUU5cRW9_Ni1HRao/edit
English, Portuguese notes, Arial, blue/white, clean media. **21 continuous slides, no appendix, 810 s planned speech** (~13.5 min + transitions). Paper/theory=1–8; dataset=9; metric/examples=10–12; quantization=13; pruning=14; result table=15; Pareto=16–17; scripted simulation=18; live latency=19; conclusions=20; references=21. Google order and all notes checked, changed slides' fresh thumbnails reviewed.

**Current intervention explanation (verified ablation/run.py and metrics-lane metadata):**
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

**Google IDs, in order:** p1,p2,p3,p18,vln_projection_v2,vln_motion_v2,p4,vln_clutter_v2,p5,p6,p7,p8,vln_quantization_v3,vln_pruning_v3,p9,p10,p11,p12,p13,p14,p15.
API traps: read normalized element.size before absolute scaling; outline.outlineFill.solidFill; empty new notes cannot deleteText ALL. image_uris supports one local image path/call. Signed thumbnail URLs stay ignored. Read fresh deck before edits to preserve user's changes.
