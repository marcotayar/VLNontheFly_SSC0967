#!/usr/bin/env python3
"""Prepare camera, depth, mask and poses into ROS replay frames; camera-centered simulated cloud."""
import io,json,sys,zipfile
from pathlib import Path
from types import SimpleNamespace
import cv2,numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'mira_vln/scripts'))
from projection import rotation
manifest=Path(sys.argv[1]) if len(sys.argv)>1 else root/'data/replay/pilot/manifest.jsonl';rows=list(map(json.loads,manifest.read_text().splitlines())); dirs=Path(sys.argv[2]) if len(sys.argv)>2 else root/'data/replay/pilot/frames';dirs.mkdir(parents=True,exist_ok=True)
E=np.array([[0,1,0],[1,0,0],[0,0,-1]]); A=np.array([[0,0,1],[1,0,0],[0,1,0]]); B=np.diag([1,-1,-1]); anchor={}
for row in rows:
 env,traj,t=row['environment'],row['trajectory'],row['frame']; base=f'{env}/Data_easy/{traj}'; folder=root/'data/tartanair/raw'/env/'Data_easy';key=(env,traj)
 with zipfile.ZipFile(folder/'image_lcam_front.zip') as iz,zipfile.ZipFile(folder/'depth_lcam_front.zip') as dz,zipfile.ZipFile(folder/'seg_lcam_front.zip') as sz:
  poses=np.loadtxt(io.BytesIO(iz.read(base+'/pose_lcam_front.txt'))); raw=cv2.imdecode(np.frombuffer(dz.read(f'{base}/depth_lcam_front/{t:06d}_lcam_front_depth.png'),np.uint8),cv2.IMREAD_UNCHANGED); seg=np.array(Image.open(io.BytesIO(sz.read(f'{base}/seg_lcam_front/{t:06d}_lcam_front_seg.png'))))
  frames=sorted(n for n in iz.namelist() if n.startswith(base+'/image_lcam_front/') and n.endswith('.png'));assert len(frames)==len(poses) and int(Path(frames[t]).name[:6])==t
 depth=raw.view('<f4').squeeze();q=poses[t,3:7];R=rotation(SimpleNamespace(x=q[0],y=q[1],z=q[2],w=q[3])); world_camera=E@R@A;world_body=E@R@B
 anchor.setdefault(key, E@poses[t,:3]); pos=E@poses[t,:3]-anchor[key]
 yy,xx=np.indices(depth.shape); valid=np.isfinite(depth)&(depth>.25)&(depth<6.0)&(xx%4==0)&(yy%4==0);z=depth[valid];u=xx[valid];v=yy[valid]
 optical=np.column_stack(((u-320)*z/320,(v-320)*z/320,z));cloud=(optical@world_camera.T+pos).astype(np.float32)
 np.savez_compressed(dirs/(row['id']+'.npz'),cloud=cloud,position=pos,camera_q=Rotation.from_matrix(world_camera).as_quat(),body_q=Rotation.from_matrix(world_body).as_quat(),camera_R=world_camera,mask=(seg==row['semantic_class_id']),u=u,v=v)
 print(row['id'],'points',len(cloud),'class pixels',int((seg==row['semantic_class_id']).sum()))
