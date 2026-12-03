#!/usr/bin/env python3
"""Felipe Tommaselli's metric: does the recorded future camera path pass through the chosen cell?

For each TartanAir case (frame T) the camera positions of frames T+1..T+10 (1 s at 10 Hz) are expressed in
the optical frame of T and projected into the T image (640x640, f = 320); positions behind the camera or
outside the image are dropped. The per-case result is the number of projected positions in each 3x3 cell.
A configuration scores 1 on a case when its accepted cell contains at least one projected position
(rejected answers score 0). Cases with no visible future position are excluded and counted.

Caveat: the recorded trajectory is not conditioned on the instruction (the camera was not flying to the
requested object), so this measures agreement with the dataset motion, not task success. It is reported
next to the object-distance metric, not instead of it.

Writes data/waypoint-eval/path-in-cell.json, read by eval/waypoint_metrics.py.
"""
import io, json, sys, zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mira_vln' / 'scripts'))
from projection import rotation  # noqa: E402

HORIZON = 10
E = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]])  # NED -> z-up, as replay/prepare.py
A = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]])   # optical -> camera body

cases = [json.loads(line) for line in Path('data/tartanair/pilot/manifest.jsonl').read_text().splitlines() if line.strip()]
poses, out = {}, {}
for case in cases:
    env, traj, t = case['environment'], case['trajectory'], int(Path(case['mask_path']).name[:6])
    if (env, traj) not in poses:
        with zipfile.ZipFile(Path('data/tartanair/raw') / env / 'Data_easy' / 'image_lcam_front.zip') as iz:
            poses[env, traj] = np.loadtxt(io.BytesIO(iz.read(f'{env}/Data_easy/{traj}/pose_lcam_front.txt')))
    p = poses[env, traj]
    q = p[t, 3:7]
    rwc = E @ rotation(SimpleNamespace(x=q[0], y=q[1], z=q[2], w=q[3])) @ A  # optical(T) -> world
    future = (E @ p[t + 1:t + 1 + HORIZON, :3].T).T - E @ p[t, :3]
    opt = future @ rwc  # world offsets -> optical frame of T
    counts = [0] * 9
    for x, y, z in opt:
        if z <= 0.05:
            continue
        u, v = 320 + 320 * x / z, 320 + 320 * y / z
        if 0 <= u < 640 and 0 <= v < 640:
            counts[int(v // (640 / 3)) * 3 + int(u // (640 / 3))] += 1
    out[case['id']] = {'frames': len(future), 'travel_m': float(np.linalg.norm(future[-1])) if len(future) else 0.0,
                       'cell_counts': counts}
Path('data/waypoint-eval/path-in-cell.json').write_text(json.dumps(out, indent=1))
visible = sum(sum(v['cell_counts']) > 0 for v in out.values())
print(f'{visible}/{len(out)} cases with a visible future path; median 1 s travel '
      f"{np.median([v['travel_m'] for v in out.values()]):.2f} m")
