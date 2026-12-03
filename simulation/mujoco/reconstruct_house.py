#!/usr/bin/env python3
"""Reconstruct a single TartanAir RGB-D frame as a textured, incomplete mesh.

It contains only surfaces visible from the chosen source frame; not a watertight
scene, collision model, or original interactive TartanAir environment.
"""
import json
import zipfile
from pathlib import Path
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[2];SRC=ROOT/'data/tartanair/raw/ArchVizTinyHouseDay/Data_easy';OUT=ROOT/'data/mujoco/house-reconstruction';BASE='ArchVizTinyHouseDay/Data_easy/P005';FRAME=25;STEP=4

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(SRC/'image_lcam_front.zip') as z:
        rgb=cv2.imdecode(np.frombuffer(z.read(f'{BASE}/image_lcam_front/{FRAME:06d}_lcam_front.png'),np.uint8),cv2.IMREAD_COLOR)
    with zipfile.ZipFile(SRC/'depth_lcam_front.zip') as z:
        raw=cv2.imdecode(np.frombuffer(z.read(f'{BASE}/depth_lcam_front/{FRAME:06d}_lcam_front_depth.png'),np.uint8),cv2.IMREAD_UNCHANGED)
    depth=raw.view('<f4').squeeze()[::STEP,::STEP];img=rgb[::STEP,::STEP];h,w=depth.shape
    # OBJ texture coordinates use bottom-left origin.
    if not cv2.imwrite(str(OUT/'house-texture.png'),img):raise RuntimeError('texture write failed')
    yy,xx=np.indices((h,w));z=depth;valid=np.isfinite(z)&(z>.25)&(z<8.)
    # The procedural vehicle starts at (0,0,1.2), looking toward world +Y.
    # ROS optical x right, y down, z forward maps to world (+X,-Z,+Y).
    x=(xx*STEP-320)*z/320;y=(yy*STEP-320)*z/320
    world=np.stack((x,z,1.2-y),axis=-1);world[~valid]=[0,0,0]
    with (OUT/'house.obj').open('w') as f:
        for p in world.reshape(-1,3):f.write('v %.6f %.6f %.6f\n'%tuple(p))
        for v in range(h):
            for u in range(w):f.write('vt %.8f %.8f\n'%(u/(w-1),1-v/(h-1)))
        faces=0
        for v in range(h-1):
            for u in range(w-1):
                for tri in [((v,u),(v+1,u),(v,u+1)),((v+1,u),(v+1,u+1),(v,u+1))]:
                    ds=np.array([depth[a,b] for a,b in tri]);
                    if not all(valid[a,b] for a,b in tri) or np.ptp(ds)>0.12+0.04*np.min(ds):continue
                    ids=[a*w+b+1 for a,b in tri]
                    f.write('f '+' '.join(f'{i}/{i}' for i in ids)+'\n');faces+=1
    meta={'source':'TartanAir ArchVizTinyHouseDay P005 frame 25 RGB-D','grid_step_px':STEP,'vertices':h*w,'faces':faces,'limits':'single frame, incomplete unobserved geometry; not a validated collision mesh'}
    (OUT/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta))

if __name__=='__main__':main()
