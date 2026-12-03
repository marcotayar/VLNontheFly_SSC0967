#!/usr/bin/env python3
"""Reconstruct partial house surfaces from multiple registered TartanAir RGB-D frames.

Frame poses are dataset ground truth. This is incomplete visual geometry and
must not be used as a validated collision model or presented as live mapping.
"""
import io,json,zipfile,os
from pathlib import Path
import cv2,numpy as np
from scipy.spatial.transform import Rotation
ROOT=Path(__file__).resolve().parents[2];SRC=ROOT/'data/tartanair/raw/ArchVizTinyHouseDay/Data_easy';OUT=ROOT/'data/mujoco'/os.environ.get('VLN_RECONSTRUCTION_NAME','living-reconstruction')
BASE='ArchVizTinyHouseDay/Data_easy/'+os.environ.get('VLN_SEQUENCE','P003');FRAMES=[int(x) for x in os.environ.get('VLN_RECONSTRUCTION_FRAMES','20,25,30,35,40').split(',')];ANCHOR=int(os.environ.get('VLN_ANCHOR_FRAME','25'));STEP=3
E=np.array([[0,1,0],[1,0,0],[0,0,-1]]);A=np.array([[0,0,1],[1,0,0],[0,1,0]])
BODY=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
OPTICAL=np.array([[0.,0.,1.],[-1.,0.,0.],[0.,-1.,0.]])
START_ROT=BODY@OPTICAL;START=np.array([0.,0.,1.2])

def main():
 OUT.mkdir(parents=True,exist_ok=True);summaries=[]
 with zipfile.ZipFile(SRC/'image_lcam_front.zip') as iz,zipfile.ZipFile(SRC/'depth_lcam_front.zip') as dz:
  poses=np.loadtxt(io.BytesIO(iz.read(BASE+'/pose_lcam_front.txt')));r0=E@Rotation.from_quat(poses[ANCHOR,3:7]).as_matrix()@A;alignment=START_ROT@r0.T
  for frame in FRAMES:
   rgb=cv2.imdecode(np.frombuffer(iz.read(f'{BASE}/image_lcam_front/{frame:06d}_lcam_front.png'),np.uint8),cv2.IMREAD_COLOR)
   raw=cv2.imdecode(np.frombuffer(dz.read(f'{BASE}/depth_lcam_front/{frame:06d}_lcam_front_depth.png'),np.uint8),cv2.IMREAD_UNCHANGED)
   depth=raw.view('<f4').squeeze()[::STEP,::STEP];h,w=depth.shape;yy,xx=np.indices((h,w));valid=np.isfinite(depth)&(depth>.25)&(depth<8.)
   p=START+alignment@E@(poses[frame,:3]-poses[ANCHOR,:3]);R=alignment@E@Rotation.from_quat(poses[frame,3:7]).as_matrix()@A
   z=depth;x=(xx*STEP-320)*z/320;y=(yy*STEP-320)*z/320;xyz=np.stack((x,y,z),axis=-1)@R.T+p;xyz[~valid]=[0,0,0]
   cv2.imwrite(str(OUT/f'texture-{frame:03d}.png'),rgb)
   count=0
   with (OUT/f'mesh-{frame:03d}.obj').open('w') as f:
    for v in xyz.reshape(-1,3):f.write('v %.6f %.6f %.6f\n'%tuple(v))
    for v in range(h):
     for u in range(w):f.write('vt %.8f %.8f\n'%(u*STEP/639,1-v*STEP/639))
    for v in range(h-1):
     for u in range(w-1):
      for tri in [((v,u),(v+1,u),(v,u+1)),((v+1,u),(v+1,u+1),(v,u+1))]:
       ds=np.array([depth[a,b] for a,b in tri])
       if not all(valid[a,b] for a,b in tri) or np.ptp(ds)>.12+.04*np.min(ds):continue
       ids=[a*w+b+1 for a,b in tri];f.write('f '+' '.join(f'{i}/{i}' for i in ids)+'\n');count+=1
   summaries.append({'frame':frame,'faces':count,'position':p.tolist()});print(frame,count,flush=True)
 (OUT/'metadata.json').write_text(json.dumps({'source':BASE,'anchor':ANCHOR,'frames':summaries,'pixel_step':STEP,'limits':'registered recorded RGB-D; visual meshes incomplete and not a validated collision scene'},indent=2)+'\n')
if __name__=='__main__':main()
