#!/usr/bin/env python3
"""Project recorded future camera positions in TartanAir scene previews.

Reference motion is not a predicted, planned, or executed vehicle trajectory.
"""
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/tartanair/raw'
OUT = ROOT / 'data/presentation/scene-reference-paths'
PATTERN = re.compile(r'^([^/]+)/Data_easy/(P\d+)/image_lcam_front/(\d+)_lcam_front\.png$')
AXES = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    for folder in sorted(DATA.glob('*/Data_easy')):
        if not (folder / 'image_lcam_front.zip').exists() or not (folder / 'depth_lcam_front.zip').exists():
            continue
        with zipfile.ZipFile(folder / 'image_lcam_front.zip') as images, zipfile.ZipFile(folder / 'depth_lcam_front.zip') as depths:
            sequences = {}
            for name in images.namelist():
                match = PATTERN.match(name)
                if match and match.group(1) == folder.parent.name:
                    sequences.setdefault(match.group(2), []).append((int(match.group(3)), name))
            for sequence, items in sorted(sequences.items()):
                items.sort()
                base = f'{folder.parent.name}/Data_easy/{sequence}'
                poses = np.loadtxt(io.BytesIO(images.read(base + '/pose_lcam_front.txt')))
                if [i for i, _ in items] != list(range(len(poses))):
                    raise ValueError(f'Images and poses do not align for {base}')
                dest = OUT / f'{folder.parent.name}-{sequence}-reference.mp4'
                cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '640x640', '-r', '10', '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(dest)]
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                n_visible = []; line_pixels = []
                try:
                    for index, name in items:
                        image = cv2.imdecode(np.frombuffer(images.read(name), np.uint8), cv2.IMREAD_COLOR)
                        raw = cv2.imdecode(np.frombuffer(depths.read(f'{base}/depth_lcam_front/{index:06d}_lcam_front_depth.png'), np.uint8), cv2.IMREAD_UNCHANGED)
                        depth = raw.view('<f4').squeeze()
                        future = (poses[index+1:min(len(poses), index+61), :3] - poses[index, :3]) @ Rotation.from_quat(poses[index, 3:7]).as_matrix() @ AXES
                        runs, run = [], []
                        for x, y, z in future:
                            good = False
                            if z > .1:
                                u, v = int(round(320 + 320*x/z)), int(round(320 + 320*y/z))
                                good = 0 <= u < 640 and 0 <= v < 640 and np.isfinite(depth[v, u]) and z <= float(depth[v, u]) + .1
                            if good:
                                run.append((u, v))
                            else:
                                if len(run) > 1: runs.append(run)
                                run = []
                        if len(run) > 1: runs.append(run)
                        n_visible.append(sum(len(r) for r in runs))
                        line_pixels.append(sum(sum(np.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(r, r[1:])) for r in runs))
                        for run in runs:
                            pts = np.asarray(run, np.int32).reshape(-1, 1, 2)
                            cv2.polylines(image, [pts], False, (245, 220, 190), 9, cv2.LINE_AA)
                            cv2.polylines(image, [pts], False, (210, 110, 15), 5, cv2.LINE_AA)
                        proc.stdin.write(image.tobytes())
                    proc.stdin.close()
                    if proc.wait() != 0:
                        raise RuntimeError(f'ffmpeg failed: {dest}')
                except BaseException:
                    proc.kill(); proc.wait(); raise
                info = {'scene': folder.parent.name, 'sequence': sequence, 'frames': len(items), 'fps': 10, 'frames_with_visible_line': sum(n > 0 for n in n_visible), 'median_visible_line_pixels': float(np.median(line_pixels)), 'video': dest.name}
                report.append(info)
                print(json.dumps(info), flush=True)
    (OUT / 'inventory.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
