#!/usr/bin/env python3
"""Offline depth-derived projection replay; not the live ROS pipeline."""
import io,json,sys,zipfile
from pathlib import Path
from types import SimpleNamespace
import cv2, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'mira_vln/scripts'))
from projection import REGIONS,rotation,surface,approach
manifest=ROOT/'data/combined/pilot/manifest.jsonl'
rows=[json.loads(x) for x in manifest.read_text().splitlines() if 'tartanair-' in x]
res=[json.loads(x) for x in (ROOT/'ablation/results/study-gate-freshness/4b-fp16.jsonl').read_text().splitlines()]
preds={x['id']:x for x in res if x['type']=='prediction'}
fig,axes=plt.subplots(4,2,figsize=(14,23),constrained_layout=True)
records=[]
for ax,row in zip(axes.flat,rows):
    pred=preds[row['id']]; reg=pred['answer']['region']; reg='CENTER' if reg=='MIDDLE-CENTER' else reg
    env,traj=row['environment'],row['trajectory']; frame=int(Path(row['mask_path']).name[:6]); base=f'{env}/Data_easy/{traj}'
    folder=ROOT/'data/tartanair/raw'/env/'Data_easy'
    with zipfile.ZipFile(folder/'image_lcam_front.zip') as z:
        poses=np.loadtxt(io.BytesIO(z.read(base+'/pose_lcam_front.txt')))
        frames=sorted(n for n in z.namelist() if n.startswith(base+'/image_lcam_front/') and n.endswith('.png'))
    assert frame<len(poses) and int(Path(frames[frame]).name[:6])==frame and len(frames)==len(poses), (row['id'],len(frames),len(poses))
    with zipfile.ZipFile(folder/'depth_lcam_front.zip') as z:
        raw=z.read(f'{base}/depth_lcam_front/{frame:06d}_lcam_front_depth.png')
    raw=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_UNCHANGED)
    depth=raw.view('<f4').squeeze(-1)
    h,w=depth.shape; yy,xx=np.indices((h,w)); z=depth.ravel(); u=xx.ravel(); v=yy.ravel()
    valid=np.isfinite(z)&(z>0)&(z<50)
    z,u,v=z[valid],u[valid],v[valid]
    optical=np.column_stack(((u-320)*z/320,(v-320)*z/320,z))
    q=poses[frame,3:7]; R=rotation(SimpleNamespace(x=q[0],y=q[1],z=q[2],w=q[3]))
    # Dataset pose is NED; optical x right/y down/z forward -> NED body x forward/y right/z down.
    body_from_opt=np.array([[0,0,1],[1,0,0],[0,1,0]])
    enu_from_ned=np.array([[0,1,0],[1,0,0],[0,0,-1]])
    camera_rotation=enu_from_ned@R@body_from_opt
    points=optical@camera_rotation.T
    origin=np.zeros(3); k=[320,0,320,0,320,320,0,0,1]
    target=surface(points,origin,camera_rotation,k,w,h,REGIONS.index(reg),.25,4.,5) if reg in REGIONS else None
    goal=approach(origin,target,.8,1.5) if target is not None else None
    # A single-frame depth projection, not the planner's accumulated local map.
    select=np.arange(len(points))%18==0
    ax.scatter(points[select,0],points[select,1],s=.2,c=points[select,2],cmap='viridis',vmin=-2,vmax=2,alpha=.55)
    future=(poses[frame:min(frame+31,len(poses)),:3]-poses[frame,:3])@enu_from_ned.T
    ax.plot(future[:,0],future[:,1],color='deepskyblue',lw=2,label='recorded future trajectory')
    ax.scatter([0],[0],c='black',marker='^',s=70,label='camera')
    if target is not None: ax.scatter([target[0]],[target[1]],c='red',marker='x',s=80,label='selected depth point')
    if goal is not None: ax.scatter([goal[0]],[goal[1]],c='orange',marker='*',s=130,label='offline candidate goal')
    ax.set(xlim=(-5,5),ylim=(-5,5),xlabel='east offset (m)',ylabel='north offset (m)',title=f"{env} {traj} frame {frame}: {row['target']} / {reg}\n"+('candidate calculated' if goal is not None else 'no candidate (depth/standoff)'))
    ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=7,loc='upper right')
    records.append({'id':row['id'],'region':reg,'frame':frame,'pose_count':len(poses),'frame_count':len(frames),'target_enu_m':target.tolist() if target is not None else None,'candidate_goal_enu_m':goal.tolist() if goal is not None else None,'warning':'offline single-frame dense depth; no live gate, planner, consensus, freshness or collision validation'})
fig.suptitle('Offline replay: depth-derived cloud and gate geometry (not a live ROS result)',fontsize=15)
fig.savefig(ROOT/'review/tartanair-offline-geometry.png',dpi=110);plt.close(fig)
(ROOT/'review/tartanair-offline-geometry.json').write_text(json.dumps(records,indent=2)+'\n')
print('rendered',len(records),'samples;',sum(r['candidate_goal_enu_m'] is not None for r in records),'candidate goals')
