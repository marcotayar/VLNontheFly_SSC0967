#!/usr/bin/env python3
"""Project future recorded TartanAir camera poses into the current camera frame."""
import io,subprocess,zipfile,json
from pathlib import Path
import numpy as np,cv2
from scipy.spatial.transform import Rotation
root=Path(__file__).resolve().parents[1];out=root/'data/presentation';out.mkdir(parents=True,exist_ok=True);A=np.array([[0,0,1],[1,0,0],[0,1,0]])
examples=[('ArchVizTinyHouseDay','P002',23,101,'house-reference-path'),('AmericanDiner','P005',18,98,'diner-reference-path')];summary={}
for env,traj,start,end,name in examples:
 base=f'{env}/Data_easy/{traj}';folder=root/'data/tartanair/raw'/env/'Data_easy';video=[];counts=[]
 with zipfile.ZipFile(folder/'image_lcam_front.zip') as iz,zipfile.ZipFile(folder/'depth_lcam_front.zip') as dz:
  poses=np.loadtxt(io.BytesIO(iz.read(base+'/pose_lcam_front.txt')))
  for frame in range(start,end):
   im=cv2.imdecode(np.frombuffer(iz.read(f'{base}/image_lcam_front/{frame:06d}_lcam_front.png'),np.uint8),cv2.IMREAD_COLOR)
   depth=cv2.imdecode(np.frombuffer(dz.read(f'{base}/depth_lcam_front/{frame:06d}_lcam_front_depth.png'),np.uint8),cv2.IMREAD_UNCHANGED).view('<f4').squeeze()
   future=(poses[frame+1:min(len(poses),frame+61),:3]-poses[frame,:3])@Rotation.from_quat(poses[frame,3:7]).as_matrix()@A
   runs=[];run=[];visible=0
   for x,y,z in future:
    valid=False
    if z>.10:
     u=int(round(320+320*x/z));v=int(round(320+320*y/z))
     if 0<=u<640 and 0<=v<640 and np.isfinite(depth[v,u]) and z<=float(depth[v,u])+.10:valid=True
    if valid:run.append((u,v));visible+=1
    else:
     if len(run)>1:runs.append(run)
     run=[]
   if len(run)>1:runs.append(run)
   for run in runs:
    points=np.array(run,np.int32).reshape(-1,1,2);cv2.polylines(im,[points],False,(245,220,190),9,cv2.LINE_AA);cv2.polylines(im,[points],False,(210,110,15),5,cv2.LINE_AA)
   counts.append({'frame':frame,'visible_future_positions':visible});video.append(im)
 tmp=out/(name+'-tmp.mp4');w=cv2.VideoWriter(str(tmp),cv2.VideoWriter_fourcc(*'mp4v'),10,(640,640));assert w.isOpened()
 for im in video:w.write(im)
 w.release();subprocess.run(['ffmpeg','-v','error','-y','-i',str(tmp),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(out/(name+'.mp4'))],check=True);tmp.unlink();summary[name]=counts;print(name,'frames',len(counts),'median visible samples',np.median([c['visible_future_positions'] for c in counts]))
(out/'reference-path-frames.json').write_text(json.dumps(summary,indent=2)+'\n')
