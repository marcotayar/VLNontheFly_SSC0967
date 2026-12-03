#!/usr/bin/env python3
"""Text-free waypoint video: the VLM answers every frame, the gate's path is projected into the camera.

Per frame: VLM cell -> unchanged projection.surface (GT depth) -> 3D object point (white dot). The gate
moves the drone level toward it and stops standoff_m = 0.8 m short (repeated 1.5 m steps end there): blue
marker at flight height, joined to its floor track (light blue line from below the drone). Light fill and outline =
ground-truth object mask. No path when the gate would reject the answer. Points hidden behind GT depth.

Usage: python3 eval/render_clip_video.py <clip> [config]   e.g. diner-seat 4b-int4
Writes data/waypoint-eval/clips/<clip>/<config>.mp4 and <config>-frames.json (per-frame error, SR@1 m).
"""
import io, json, subprocess, sys, tempfile, zipfile
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mira_vln' / 'scripts'))
from projection import approach, rotation, surface  # noqa: E402
from waypoint_metrics import K, MAX_DEPTH, MIN_DEPTH, MIN_PIXELS, SIZE, F, gate_cell  # noqa: E402

STANDOFF = 0.8  # mira_vln/config/region_gate.yaml
E = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]])  # NED -> z-up, as replay/prepare.py
A = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]])   # optical -> camera body
BLUE, MID, LIGHT, WHITE = (145, 61, 11), (213, 123, 58), (240, 200, 169), (255, 255, 255)  # BGR

clip = sys.argv[1]
config = sys.argv[2] if len(sys.argv) > 2 else '4b-int4'
folder_out = Path('data/waypoint-eval/clips') / clip
rows = [json.loads(line) for line in (folder_out / 'manifest.jsonl').read_text().splitlines()]
preds = {r['id']: r for r in map(json.loads, (folder_out / f'{config}.jsonl').read_text().splitlines())
         if r.get('type') == 'prediction'}
env, traj = rows[0]['environment'], rows[0]['trajectory']
folder, base = Path('data/tartanair/raw') / env / 'Data_easy', f'{env}/Data_easy/{traj}'
iz, dz, sz = (zipfile.ZipFile(folder / f'{k}_lcam_front.zip') for k in ('image', 'depth', 'seg'))
poses = np.loadtxt(io.BytesIO(iz.read(f'{base}/pose_lcam_front.txt')))

frames = []
for r in rows:
    t = r['frame']
    depth = cv2.imdecode(np.frombuffer(dz.read(f'{base}/depth_lcam_front/{t:06d}_lcam_front_depth.png'), np.uint8),
                         cv2.IMREAD_UNCHANGED).view('<f4').squeeze()
    seg = np.array(Image.open(io.BytesIO(sz.read(f'{base}/seg_lcam_front/{t:06d}_lcam_front_seg.png'))))
    q = poses[t, 3:7]
    rwc = E @ rotation(SimpleNamespace(x=q[0], y=q[1], z=q[2], w=q[3])) @ A  # optical -> world
    frames.append((r, depth, seg, rwc, E @ poses[t, :3]))

# One floor height per clip: lowest 1st percentile of world height of nearby depth points.
floor = np.inf
for _, depth, _, rwc, pos in frames:
    v, u = np.indices(depth.shape)
    ok = np.isfinite(depth) & (depth > 0.1) & (depth < 8)
    pts = np.stack(((u[ok] - K[2]) * depth[ok] / F, (v[ok] - K[5]) * depth[ok] / F, depth[ok]), -1) @ rwc.T + pos
    floor = min(floor, np.percentile(pts[:, 2], 1))


def draw_polyline(img, depth, world, rwc, pos, color, width):
    """Project world points; draw only segments whose ends are in front and not behind the depth image."""
    opt = (world - pos) @ rwc
    prev = None
    for p in opt:
        cur = None
        if p[2] > 0.05:
            u, v = 320 + F * p[0] / p[2], 320 + F * p[1] / p[2]
            iu, iv = int(round(u)), int(round(v))
            if 0 <= iu < SIZE and 0 <= iv < SIZE and (not np.isfinite(depth[iv, iu]) or p[2] <= depth[iv, iu] + 0.10):
                cur = (iu, iv)
            elif not (0 <= iu < SIZE and 0 <= iv < SIZE):
                cur = (int(np.clip(u, -2000, 2000 + SIZE)), int(np.clip(v, -2000, 2000 + SIZE)))
        if prev is not None and cur is not None:
            cv2.line(img, prev, cur, color, width, cv2.LINE_AA)
        prev = cur


def dot(img, depth, world, rwc, pos, radius, fill, ring):
    p = (world - pos) @ rwc
    if p[2] <= 0.05:
        return
    iu, iv = int(round(320 + F * p[0] / p[2])), int(round(320 + F * p[1] / p[2]))
    if 0 <= iu < SIZE and 0 <= iv < SIZE and p[2] <= depth[iv, iu] + 0.15:
        cv2.circle(img, (iu, iv), radius, fill, -1, cv2.LINE_AA)
        cv2.circle(img, (iu, iv), radius, ring, 2, cv2.LINE_AA)


log = []
with tempfile.TemporaryDirectory() as tmp:
    for k, (r, depth, seg, rwc, pos) in enumerate(frames):
        img = cv2.imread(str(folder_out / r['image']))
        mask = (seg == r['semantic_class_id']).astype(np.uint8)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        fill = img.copy()
        fill[mask > 0] = LIGHT
        img = cv2.addWeighted(fill, 0.35, img, 0.65, 0)
        cv2.drawContours(img, contours, -1, LIGHT, 3, cv2.LINE_AA)
        v, u = np.indices(depth.shape)
        opt_all = np.stack(((u - K[2]) * depth / F, (v - K[5]) * depth / F, depth), -1)
        cell = gate_cell(preds[r['id']]) if r['id'] in preds else None
        goal = None if cell is None else surface(opt_all.reshape(-1, 3), np.zeros(3), np.eye(3), K, SIZE, SIZE,
                                                    cell, MIN_DEPTH, MAX_DEPTH, MIN_PIXELS)
        error = None
        if goal is not None:
            target = opt_all[(seg == r['semantic_class_id']) & np.isfinite(depth) & (depth > 0)]
            error = float(np.sqrt(((target - goal) ** 2).sum(1).min())) if len(target) else None
            g = pos + rwc @ goal
            stop = approach(pos.copy(), g, STANDOFF, np.inf)
            stop = pos.copy() if stop is None else stop
            track = np.linspace([pos[0], pos[1], floor], [stop[0], stop[1], floor], 80)
            draw_polyline(img, depth, track, rwc, pos, BLUE, 9)
            draw_polyline(img, depth, track, rwc, pos, MID, 5)
            draw_polyline(img, depth, np.linspace([stop[0], stop[1], floor], stop, 20), rwc, pos, BLUE, 3)
            draw_polyline(img, depth, np.linspace(stop, g, 20), rwc, pos, WHITE, 2)
            dot(img, depth, stop, rwc, pos, 13, BLUE, WHITE)
            dot(img, depth, g, rwc, pos, 8, WHITE, BLUE)
        log.append({'frame': r['frame'], 'cell': cell, 'error_m': error,
                    'latency_s': preds.get(r['id'], {}).get('total_seconds')})
        cv2.imwrite(f'{tmp}/{k:04d}.png', img)
    video = folder_out / f'{config}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '10', '-i', f'{tmp}/%04d.png',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', str(video)], check=True)

errors = [e['error_m'] for e in log]
hits = sum(e is not None and e <= 1.0 for e in errors)
summary = {'clip': clip, 'config': config, 'frames': len(log), 'valid_waypoints': sum(e is not None for e in errors),
           'sr_1m': hits / len(log), 'median_error_valid_m': float(np.median([e for e in errors if e is not None]))
           if any(e is not None for e in errors) else None, 'floor_z_m': float(floor), 'per_frame': log}
(folder_out / f'{config}-frames.json').write_text(json.dumps(summary, indent=1))
print(clip, config, f"SR@1m {hits}/{len(log)}", 'valid', summary['valid_waypoints'], '->', video)
