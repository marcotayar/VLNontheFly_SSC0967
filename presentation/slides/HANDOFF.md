# Slides handoff — 2026-12-03

**Active work:** user asked to promote useful appendix content and add paper/theory like the KAN talk. Revision is completed locally and in the SAME Google deck. The remaining step is user review. No new experiments required.

**Canonical deck:** https://docs.google.com/presentation/d/19wsqt8cw_0M2i1Xeps5nVfL5FPzKUU5cRW9_Ni1HRao/edit
English, 10–15 minutes, Arial, blue/white, little text in media; Portuguese notes. Now **19 continuous slides, no appendix**, 725 seconds planned speech. Grid=4, backprojection=5, supervisor/EGO-Planner/RAPTOR=6, published flights=7, planned-vs-flown Figure5/Table5=8; own study follows. Dataset GIFs=11; scripted turning simulation=16. Google order, notes and Arial were checked; new slide thumbnails reviewed.

**Files:** presentation/slides/{build_deck.py,render_bundle.py,prepare_assets.py,export_google_updates.py,deck.json,speaker-notes.md,evidence.json,results.csv,README.md,google-slides.json,validation.json}; PPTX/PDF/index.html/assets/preview/contact sheets are generated and committed with source.
Build:
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/build_deck.py
    PYTHONPATH=/tmp/vln-slides-deps python3 /home/hipolito/VLNontheFly_SSC0967/presentation/slides/render_bundle.py
Paper cached /tmp/vln-slides-paper.pdf; crop paper-planned-flown.png is new. sys_os_* tools work; exec_command fails bwrap.

**Git:** branch tartanair-replay-ablation. Previous slides commit88edcbe, simulation b0f4b34, metrics6344412. Revision is saved in the latest commit touching this directory; use git log -1 -- presentation/slides. Stage only presentation/slides/. Author via git -c: Matheus Hipólito Carvalho <102363489+MHC-CodeSmith@users.noreply.github.com>, no trailers. Never commit unrelated PRIVATE docs/FELIPE_AUDIO_TRANSCRIPTION.md. No push requested here.

**Source of truth / limits:** paper https://arxiv.org/pdf/2609.20191. Paper:13/15open flights;0.79sJetsonTensorRT. Clutter6attempts:3reached,1stoppedshort,2held; Table5 is FOUR executed runs, mean goal9.75cm/tracking17.6cm;36.3cm is mean of per-runp90s. Our67caseproxy measures surface()point→nearestGTclass BEFORE standoff/planning, not flight. 4BFP16=64%,8.9s,8.67GiB;INT4=60%,8.6s,3.50GiB. No equivalence claim. Latency12cases/config, ONE warmup/config; shared workstation. Full details in README/evidence.
Dataset GIFs are offline geometry, not planner/executed paths; simulation uses scripted cell, simplified sphere, experimental yaw and partial noncolliding reconstruction. The metrics lane already reviewed raw figures and judged evidence sufficient for course.

**Google IDs:** order = p1,p2,p3,p18,vln_projection_v2,vln_motion_v2,p4,vln_clutter_v2,p5,p6,p7,p8,p9,p10,p11,p12,p13,p14,p15. Removed p16,p17,p19. Export batches/thumbnails in ignored data/slides-google-v2/. Original notes IDs pN:notes_i3; query new IDs.
API traps: image/shape sizes normalize—read actual size before absolute scaling. Use outline.outlineFill.solidFill. Empty new notes cannot deleteText ALL; insert directly. Sidecar image_uris supports one local image path/call. Fresh thumbnails downloaded via urllib+view_image. Mean label in clutter table was widened to0.95in to avoid wrapping.
