#!/usr/bin/env python3
"""Project a captured planner path into recorded simulated camera frames.

The room mesh is incomplete and has no collisions, the body is a simplified
sphere, and the grid choice is scripted. Not live VLM inference or flight.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
OPTICAL = np.array([[0.,0.,1.],[-1.,0.,0.],[0.,-1.,0.]])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('output')
    args = parser.parse_args()
    source = ROOT / 'data/mujoco' / args.run
    output = Path(args.output).resolve()
    result = json.loads((source / 'result.json').read_text())
    frames = result['frame_poses']
    if len(frames) != result['frames'] or len(result['paths']) != 1:
        raise ValueError('need synchronized frame poses and exactly one captured planner path')
    path = np.asarray(result['paths'][0])
    accepted = next(e['time_s'] for e in result['events'] if e.get('status') == 'accepted')
    terminal = next(e['time_s'] for e in result['events'] if e.get('status') == 'reached' or e.get('status','').startswith(('failed:', 'rejected:')))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='vln-living-') as temporary:
        tmp = Path(temporary); listing = []
        for i, pose in enumerate(frames):
            image = cv2.imread(str(source / f'frame-{i:04d}.png'))
            if image is None or image.shape[:2] != (480,480):
                raise ValueError(f'missing or invalid frame {i}')
            if accepted <= pose['time_s'] < terminal:
                qw,qx,qy,qz = pose['quaternion_wxyz']
                rotation = Rotation.from_quat([qx,qy,qz,qw]).as_matrix() @ OPTICAL
                points = (path - np.asarray(pose['position'])) @ rotation
                runs=[]; line=[]
                for x,y,z in points:
                    if z > .1:
                        u=int(round(240+240*x/z)); v=int(round(240+240*y/z))
                        if 0 <= u < 480 and 0 <= v < 480:
                            line.append((u,v)); continue
                    if len(line)>1: runs.append(line)
                    line=[]
                if len(line)>1: runs.append(line)
                for line in runs:
                    pts=np.asarray(line,np.int32).reshape(-1,1,2)
                    cv2.polylines(image,[pts],False,(255,235,210),7,cv2.LINE_AA)
                    cv2.polylines(image,[pts],False,(220,105,20),4,cv2.LINE_AA)
            frame=tmp/f'{i:04d}.png';cv2.imwrite(str(frame),image)
            duration = max(.001, frames[i+1]['time_s']-pose['time_s']) if i+1<len(frames) else .1
            listing.append(f"file '{frame}'\nduration {duration:.6f}\n")
        listing.append(f"file '{frame}'\n")
        concat=tmp/'frames.txt';concat.write_text(''.join(listing))
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(concat),'-vf','fps=15','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],check=True)
    print(f'{output}: {len(frames)} captured frames; wall-clock timing resampled at 15 fps')

if __name__ == '__main__':
    main()
