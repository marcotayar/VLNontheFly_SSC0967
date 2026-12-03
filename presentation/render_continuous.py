#!/usr/bin/env python3
"""Overlay captured diagnostic planner paths on consecutive replay frames.

The camera follows recorded poses, not planner commands. A path is removed as
soon as the planner reports failure or completion. No predictions are invented.
"""
import json
import subprocess
import zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / 'data/replay/results/AmericanDiner-seat-continuous/ros-results.json'
DATA = ROOT / 'data/tartanair/raw/AmericanDiner/Data_easy'
OUT = ROOT / 'data/presentation'
BASE = 'AmericanDiner/Data_easy/P005'


def render():
    records = json.loads(RECORDS.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / 'diner-continuous-planner-tmp.mp4'
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*'mp4v'), 10, (640, 640))
    if not writer.isOpened():
        raise RuntimeError('Could not open video writer')
    active = []
    stats = []
    try:
        with zipfile.ZipFile(DATA / 'image_lcam_front.zip') as images, zipfile.ZipFile(DATA / 'depth_lcam_front.zip') as depths:
            for rec in records:
                i = rec['frame']
                image = cv2.imdecode(np.frombuffer(images.read(f'{BASE}/image_lcam_front/{i:06d}_lcam_front.png'), np.uint8), cv2.IMREAD_COLOR)
                raw = cv2.imdecode(np.frombuffer(depths.read(f'{BASE}/depth_lcam_front/{i:06d}_lcam_front_depth.png'), np.uint8), cv2.IMREAD_UNCHANGED)
                depth = raw.view('<f4').squeeze()
                if rec.get('debug_paths'):
                    active = rec['debug_paths'][-1:]
                if any(kind == 'planner' and (event.startswith(('failed:', 'rejected:')) or event == 'reached') for kind, event in rec['events']):
                    active = []
                visible = 0
                for path in active:
                    points = (np.asarray(path) - np.asarray(rec['camera_position'])) @ np.asarray(rec['camera_rotation'])
                    runs, run = [], []
                    for x, y, z in points:
                        good = False
                        if z > .1:
                            u, v = round(320 + 320*x/z), round(320 + 320*y/z)
                            good = 0 <= u < 640 and 0 <= v < 640 and np.isfinite(depth[v, u]) and z <= float(depth[v, u]) + .1
                        if good:
                            run.append((u, v)); visible += 1
                        else:
                            if len(run) > 1: runs.append(run)
                            run = []
                    if len(run) > 1: runs.append(run)
                    for run in runs:
                        line = np.asarray(run, dtype=np.int32).reshape(-1, 1, 2)
                        cv2.polylines(image, [line], False, (245, 220, 190), 9, cv2.LINE_AA)
                        cv2.polylines(image, [line], False, (210, 110, 15), 5, cv2.LINE_AA)
                stats.append({'frame': i, 'active_path': bool(active), 'visible_samples': visible, 'events': rec['events']})
                writer.write(image)
    finally:
        writer.release()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp), '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUT / 'diner-continuous-planner.mp4')], check=True)
    tmp.unlink()
    (OUT / 'diner-continuous-planner-frames.json').write_text(json.dumps(stats, indent=2) + '\n')
    print(f'{len(stats)} frames; {sum(s["active_path"] for s in stats)} with an active plan; {sum(s["visible_samples"] > 0 for s in stats)} with visible points')


if __name__ == '__main__':
    render()
