#!/usr/bin/env python3
"""Extract consecutive TartanAir frames for the waypoint videos and write one runner manifest per clip.

Clips were chosen so the target class stays visible (> 800 px) in every frame while the camera approaches.
Output: data/waypoint-eval/clips/<name>/images/*.png and manifest.jsonl (id, image, target, expected_regions).
"""
import io, json, zipfile
from pathlib import Path

import numpy as np
from PIL import Image

CLIPS = {  # name: (environment, trajectory, first frame, frames, target, semantic class id from the pilot manifest)
    'diner-seat': ('AmericanDiner', 'P005', 260, 60, 'seat'),
    'house-fridge': ('ArchVizTinyHouseDay', 'P002', 16, 60, 'fridge'),
    'house-bed': ('ArchVizTinyHouseDay', 'P001', 46, 60, 'bed'),
}
REGIONS = ('TOP-LEFT', 'TOP-CENTER', 'TOP-RIGHT', 'MIDDLE-LEFT', 'CENTER',
           'MIDDLE-RIGHT', 'BOTTOM-LEFT', 'BOTTOM-CENTER', 'BOTTOM-RIGHT')

pilot = [json.loads(line) for line in Path('data/tartanair/pilot/manifest.jsonl').read_text().splitlines()]
for name, (env, traj, first, count, target) in CLIPS.items():
    class_id = next(c['semantic_class_id'] for c in pilot if c['environment'] == env and c['target'] == target)
    out = Path('data/waypoint-eval/clips') / name
    (out / 'images').mkdir(parents=True, exist_ok=True)
    folder, base = Path('data/tartanair/raw') / env / 'Data_easy', f'{env}/Data_easy/{traj}'
    rows = []
    with zipfile.ZipFile(folder / 'image_lcam_front.zip') as iz, zipfile.ZipFile(folder / 'seg_lcam_front.zip') as sz:
        for f in range(first, first + count):
            image = out / 'images' / f'{f:06d}.png'
            if not image.exists():
                image.write_bytes(iz.read(f'{base}/image_lcam_front/{f:06d}_lcam_front.png'))
            seg = np.array(Image.open(io.BytesIO(sz.read(f'{base}/seg_lcam_front/{f:06d}_lcam_front_seg.png'))))
            mask = seg == class_id
            cells = [int(mask[r * 640 // 3:(r + 1) * 640 // 3, c * 640 // 3:(c + 1) * 640 // 3].sum()) for r in range(3) for c in range(3)]
            rows.append({'id': f'{env}_{traj}_{f:06d}_{target}', 'image': f'images/{f:06d}.png', 'target': target,
                         'expected_regions': [REGIONS[i] for i, n in enumerate(cells) if n], 'environment': env,
                         'trajectory': traj, 'frame': f, 'semantic_class_id': class_id,
                         'mask_path': f'{base}/seg_lcam_front/{f:06d}_lcam_front_seg.png'})
    (out / 'manifest.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    print(name, len(rows), 'frames, class', class_id)
