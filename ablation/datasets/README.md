# Dataset preparation

## TartanAir V2

The local pilot uses official RGB, semantic segmentation and depth archives from [TartanAir V2](https://huggingface.co/datasets/theairlabcmu/tartanair2), environments `ArchVizTinyHouseDay` and `AmericanDiner`, `Data_easy`, camera `lcam_front`. Source mappings come from `segfiles.zip` in the official `castacks/tartanairpy` repository at commit `158a6844d782942110967325ca3082f50ab2bfc7`. Raw archives and generated data live in `data/tartanair/` and are ignored by Git. The downloaded depth archives are preserved for future geometry work; the current grounding runner does not use depth.

`python3 ablation/datasets/prepare_tartanair.py` constructs `data/tartanair/pilot/manifest.jsonl` from the archives and mappings. The script samples every 30th sorted mask and caps cases per class per environment at four using seed 17. A cell is accepted when it contains at least 128 pixels and 10% of the semantic class's visible pixels; this is a heuristic and not a faithful object-instance annotation. Semantic IDs can merge several objects or contain errors; target text may be ambiguous. The labels are **automatic and unreviewed**, including those in the eight-case `smoke.jsonl`. The review image `data/tartanair/pilot/smoke-review.jpg` is for inspection only. No absent-target examples were created. Do not claim benchmark accuracy from these labels without human review, and use independent environments as splits; the current small selection is a pilot, not a representative dataset. The output file refuses overwrites to protect existing work.

Run the full pilot after reviewing labels:

```
VLN_REPEATS=1 ./ablation/matrix.sh data/tartanair/pilot/manifest.jsonl tartanair-pilot
```

Allow ample time: the workstation's current 2B inference uses slow reference kernels. The raw `depth_lcam_front.zip` files are aligned to RGB but need separate decoding and testing before 3D comparisons.

## AerialVG

The [official dataset](https://huggingface.co/datasets/IPEC-COMMUNITY/AerialVG) is gated. The user must accept its access terms and authenticate with Hugging Face; do not send tokens in chat. Once access is enabled, download the desired annotation split and corresponding images using the official dataset instructions, under `data/aerialvg/`. Then run:

```
python3 ablation/datasets/prepare_aerialvg.py --annotations data/aerialvg/annotation/vg_val_odvg.jsonl --images data/aerialvg/IMAGE_ROOT --output data/aerialvg/pilot --limit 100
```

The adapter follows the authors' ODVG loader (`filename`, `grounding.regions`, `phrase`, `bbox`) and assumes absolute `xyxy` boxes. It validates dimensions and groups identical phrases' boxes. Cells covering at least 10% of a box are accepted; captions, boxes and source image names are retained for review. The converter has been exercised on 12 actual validation images (25 phrase cases), and a contact sheet of eight boxes was visually inspected. Full annotation review is still needed before reporting results. AerialVG is a relational and sometimes multi-object task; conversion to one grid cell is a proxy and is not the original benchmark metric. Keep official validation/test splits distinct and do not infer target-absence labels.

The local selection is stored in `data/aerialvg/raw/annotation/pilot_val.jsonl` and `data/aerialvg/pilot/manifest.jsonl`; it was selected with Python random seed 17 from the validation split, at dataset revision `3e158594d1788279264c8126ef3b7f25259eab69`. `smoke.jsonl` takes the first phrase for each of eight distinct sampled images. `smoke-review.jpg` shows yellow bounding boxes and the red grid. Individual phrases can be ambiguous without the associated caption and other boxes, so results using these phrases alone must not be presented as the official AerialVG score.

The original-resolution AerialVG pilot was stopped during warmup after approximately two minutes because reference inference was slow. For the working smoke run, `smoke_640.jsonl` points to copies resized with preserved aspect ratio to a maximum dimension of 640 pixels; grid labels are unchanged, and the manifest retains original and resized dimensions. Small aerial objects lose detail when resized. Compare variants at the same resolution and never treat this infrastructure check as the official benchmark.
