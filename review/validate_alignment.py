#!/usr/bin/env python3
"""Validate dataset pose/depth alignment against independently matched RGB features."""
import io,json,zipfile,sys
from pathlib import Path
from types import SimpleNamespace
import cv2,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'mira_vln/scripts'))
from projection import rotation
rows=[json.loads(x) for x in (ROOT/'data/combined/pilot/manifest.jsonl').read_text().splitlines() if 'tartanair-' in x]
geo={x['id']:x for x in json.loads((ROOT/'review/tartanair-offline-geometry.json').read_text())}
A=np.array([[0,0,1],[1,0,0],[0,1,0]],float)
E=np.array([[0,1,0],[1,0,0],[0,0,-1]],float)
def R(p):
 q=p[3:7]; return rotation(SimpleNamespace(x=q[0],y=q[1],z=q[2],w=q[3]))
def read(z,n): return cv2.imdecode(np.frombuffer(z.read(n),np.uint8),cv2.IMREAD_UNCHANGED)
results=[]
for row in rows:
 env=row['environment']; traj=row['trajectory']; t=int(Path(row['mask_path']).name[:6]); base=f'{env}/Data_easy/{traj}'; folder=ROOT/'data/tartanair/raw'/env/'Data_easy'
 with zipfile.ZipFile(folder/'image_lcam_front.zip') as iz, zipfile.ZipFile(folder/'depth_lcam_front.zip') as dz, zipfile.ZipFile(folder/'seg_lcam_front.zip') as sz:
  poses=np.loadtxt(io.BytesIO(iz.read(base+'/pose_lcam_front.txt')))
  i0=read(iz,f'{base}/image_lcam_front/{t:06d}_lcam_front.png'); i1=read(iz,f'{base}/image_lcam_front/{t+1:06d}_lcam_front.png')
  d0=read(dz,f'{base}/depth_lcam_front/{t:06d}_lcam_front_depth.png').view('<f4').squeeze(); d1=read(dz,f'{base}/depth_lcam_front/{t+1:06d}_lcam_front_depth.png').view('<f4').squeeze()
  seg=read(sz,row['mask_path'])
 orb=cv2.ORB_create(nfeatures=3000); k0,f0=orb.detectAndCompute(i0,None); k1,f1=orb.detectAndCompute(i1,None)
 matches=cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(f0,f1,k=2); matches=[a for pair in matches if len(pair)==2 for a,b in [pair] if a.distance<.72*b.distance]
 errors=[]; zero_errors=[]; points=[]; R0,R1=R(poses[t]),R(poses[t+1]); p0,p1=poses[t,:3],poses[t+1,:3]
 for m in matches:
  x,y=k0[m.queryIdx].pt; ox,oy=k1[m.trainIdx].pt; ix,iy=int(round(x)),int(round(y)); ix=min(ix,639); iy=min(iy,639); depth=float(d0[iy,ix])
  if not np.isfinite(depth) or not .25<depth<20: continue
  cam=np.array([(x-320)*depth/320,(y-320)*depth/320,depth]); world=p0+R0@A@cam; nextcam=A.T@R1.T@(world-p1)
  if nextcam[2]<=0: continue
  px,py=320+320*nextcam[:2]/nextcam[2]
  if not (1<=px<639 and 1<=py<639): continue
  observed_depth=float(d1[int(round(py)),int(round(px))])
  if not np.isfinite(observed_depth) or abs(observed_depth-nextcam[2])>max(.15,.05*nextcam[2]): continue
  err=float(np.hypot(px-ox,py-oy)); identity=float(np.hypot(x-ox,y-oy)); errors.append(err); zero_errors.append(identity); points.append((x,y,ox,oy,px,py,err))
 errors=np.array(errors); zero_errors=np.array(zero_errors)
 tar=geo[row['id']]['target_enu_m']; pixel=None; hit=None
 if tar is not None:
  optical=A.T@R0.T@E.T@np.array(tar); x,y=320+320*optical[:2]/optical[2]; pixel=[float(x),float(y)]; hit=bool(seg[min(max(round(y),0),639),min(max(round(x),0),639)]==row['semantic_class_id'])

 n=len(errors); entry={'id':row['id'],'frame':t,'next_frame':t+1,'orb_ratio_matches':len(matches),'depth_consistent_matches':n,'median_reprojection_error_px':float(np.median(errors)) if n else None,'median_no_motion_error_px':float(np.median(zero_errors)) if n else None,'under_3px':int(np.sum(errors<3)),'under_3px_fraction':float(np.mean(errors<3)) if n else None,'surface_pixel_xy':pixel,'surface_hits_target_class':hit,'candidate_goal_enu_m':geo[row['id']]['candidate_goal_enu_m']}
 results.append(entry)
 # Images show observed matched keypoints (green) and pose/depth prediction (red) in the next frame.
 canvas=i1.copy()
 for x,y,ox,oy,px,py,err in points[:150]:
  cv2.circle(canvas,(round(ox),round(oy)),3,(0,255,0),1); cv2.circle(canvas,(round(px),round(py)),2,(0,0,255),1); cv2.line(canvas,(round(ox),round(oy)),(round(px),round(py)),(255,255,0),1)
 cv2.putText(canvas,f'green=matched red=projected | n={n} median={entry["median_reprojection_error_px"]:.2f}px' if n else 'no valid matches',(8,22),cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,255),1,cv2.LINE_AA)
 cv2.imwrite(str(ROOT/'review'/f'alignment-{env}-{traj}-{t:06d}.jpg'),canvas)
(ROOT/'review/alignment-results.json').write_text(json.dumps(results,indent=2)+'\n')
for x in results: print(x['id'], 'matches',x['depth_consistent_matches'],'median px',round(x['median_reprojection_error_px'],2) if x['median_reprojection_error_px'] is not None else None,'static',round(x['median_no_motion_error_px'],2) if x['median_no_motion_error_px'] is not None else None,'target class',x['surface_hits_target_class'])
