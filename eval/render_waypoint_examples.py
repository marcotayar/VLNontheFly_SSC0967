#!/usr/bin/env python3
"""Text-free example panels: target mask outline, chosen cell, gate waypoint (filled) and oracle waypoint (ring).

Usage: python3 eval/render_waypoint_examples.py [config] [n]   (default 4b-int4, 6 examples: 3 hits, 3 misses)
Writes data/waypoint-eval/examples-<config>.png. Text, if any, belongs in the slide.
"""
import io, json, os, sys, zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

config = sys.argv[1] if len(sys.argv) > 1 else '4b-int4'
count = int(sys.argv[2]) if len(sys.argv) > 2 else 6
out = Path(os.environ.get('WP_OUT', 'data/waypoint-eval'))
cases = {c['id']: c for c in map(json.loads, Path('data/tartanair/pilot/manifest.jsonl').read_text().splitlines())}
cells = json.loads((out / 'cell-errors.json').read_text())
per = json.loads((out / 'waypoint-per-case.json').read_text())
BLUE, LIGHT, WHITE = (145, 61, 11), (240, 200, 169), (255, 255, 255)  # BGR

done = [i for i in per if config in per[i] and per[i][config]['cell'] is not None]
hits = sorted((i for i in done if float(per[i][config]['error_m']) <= 1.0), key=lambda i: float(per[i][config]['error_m']))
miss = sorted((i for i in done if float(per[i][config]['error_m']) > 1.0), key=lambda i: -float(per[i][config]['error_m']))
pick = hits[:count // 2] + miss[:count - count // 2]


def project(p):
    return int(round(320 + 320 * p[0] / p[2])), int(round(320 + 320 * p[1] / p[2]))


tiles = []
for i in pick:
    c = cases[i]
    env, traj, frame = c['environment'], c['trajectory'], int(Path(c['mask_path']).name[:6])
    folder, base = Path('data/tartanair/raw') / env / 'Data_easy', f'{env}/Data_easy/{traj}'
    with zipfile.ZipFile(folder / 'seg_lcam_front.zip') as sz:
        seg = np.array(Image.open(io.BytesIO(sz.read(f'{base}/seg_lcam_front/{frame:06d}_lcam_front_seg.png'))))
    img = cv2.imread(str(Path('data/tartanair/pilot') / c['image']))
    mask = (seg == c['semantic_class_id']).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cell = per[i][config]['cell']
    r, k = divmod(cell, 3)
    shade = img.copy()
    cv2.rectangle(shade, (k * 213, r * 213), (k * 213 + 213, r * 213 + 213), BLUE, -1)
    img = cv2.addWeighted(shade, 0.25, img, 0.75, 0)
    for g in (213, 427):
        cv2.line(img, (g, 0), (g, 639), WHITE, 1)
        cv2.line(img, (0, g), (639, g), WHITE, 1)
    cv2.drawContours(img, contours, -1, LIGHT, 3)
    oracle = cells[i][per[i]['oracle_cell']][0]
    if oracle:
        cv2.circle(img, project(oracle), 14, WHITE, 3)
    goal = cells[i][cell][0]
    if goal:
        cv2.circle(img, project(goal), 11, BLUE, -1)
        cv2.circle(img, project(goal), 11, WHITE, 2)
    tiles.append(cv2.resize(img, (400, 400)))
    print(i, c['target'], f"error {float(per[i][config]['error_m']):.2f} m")

if tiles:
    while len(tiles) % 3:
        tiles.append(np.full_like(tiles[0], 255))
    rows = [np.hstack([t if j == 0 else np.hstack([np.full((400, 8, 3), 255, np.uint8), t]) for j, t in enumerate(tiles[s:s + 3])])
            for s in range(0, len(tiles), 3)]
    grid = rows[0]
    for row in rows[1:]:
        grid = np.vstack([grid, np.full((8, grid.shape[1], 3), 255, np.uint8), row])
    cv2.imwrite(str(out / f'examples-{config}.png'), grid)
    print('wrote', out / f'examples-{config}.png')
