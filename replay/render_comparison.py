#!/usr/bin/env python3
"""Side-by-side original camera and annotated ROS replay; saves full-res inspection frames."""
import json,sys,subprocess
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1];seq=sys.argv[1];manifest=Path(sys.argv[2]);frame_dir=Path(sys.argv[3]);folder=root/'data/replay/results'/seq;rows={r['id']:r for r in map(json.loads,manifest.read_text().splitlines())};records=json.loads((folder/'ros-results.json').read_text());imgs=folder/'review_frames';imgs.mkdir(exist_ok=True)
R=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT');normal=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15);bold=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',18)
frames=[];active_goal=None;planner_state='No planner event yet'
for index,rec in enumerate(records):
 row=rows[rec['id']]; data=np.load(frame_dir/(rec['id']+'.npz'));raw=Image.open(root/'data/replay/pilot'/row['image']).convert('RGB');mask=data['mask'];pixels=np.array(raw);pixels[mask]=(pixels[mask].astype(float)*.78+np.array([0,255,70])*.22).astype('uint8');overlay=Image.fromarray(pixels);d=ImageDraw.Draw(overlay,'RGBA');ans=rec['answer'];region=ans['region'] if ans else None
 for n in (1,2):d.line((n*640//3,0,n*640//3,640),fill=(255,255,255,210),width=2);d.line((0,n*640//3,640,n*640//3),fill=(255,255,255,210),width=2)
 if region in R:
  rr,cc=divmod(R.index(region),3);d.rectangle((cc*640//3,rr*640//3,(cc+1)*640//3-1,(rr+1)*640//3-1),outline=(255,65,65),width=5)
 pos=np.array(rec['camera_position']);rot=np.array(rec['camera_rotation']);cloud=data['cloud'];opt=(cloud-pos)@rot; valid=(opt[:,2]>.25)&(opt[:,2]<4.)
 for x,y,z in opt[valid][::18]:
  u=int(320+320*x/z);v=int(320+320*y/z)
  if 0<=u<640 and 0<=v<640:d.ellipse((u-1,v-1,u+1,v+1),fill=(80,210,255,190))
 def project(point):
  q=(np.array(point)-pos)@rot
  if q[2]<=.01:return None
  u,v=320+320*q[0]/q[2],320+320*q[1]/q[2]
  return (u,v) if 0<=u<640 and 0<=v<640 else None
 if rec['selected_surface_world'] is not None:
  p=project(rec['selected_surface_world'])
  if p:d.line((p[0]-12,p[1],p[0]+12,p[1]),fill='yellow',width=5);d.line((p[0],p[1]-12,p[0],p[1]+12),fill='yellow',width=5)
 if rec['goals']:active_goal=rec['goals'][-1]
 for a,b in rec['events']:
  if a=='planner':planner_state=b
 goalp=project(active_goal) if active_goal else None
 if goalp:d.ellipse((goalp[0]-10,goalp[1]-10,goalp[0]+10,goalp[1]+10),outline='orange',width=5)
 cmd=[project(x) for x in rec['commands']];cmd=[p for p in cmd if p is not None]
 if len(cmd)>1:d.line(cmd,fill='magenta',width=5)
 canvas=Image.new('RGB',(1280,820),'#101927');canvas.paste(raw,(0,40));canvas.paste(overlay,(640,40));d=ImageDraw.Draw(canvas)
 d.text((14,10),'CAMERA IMAGE',font=bold,fill='white');d.text((654,10),'GRID + DATASET / ROS OVERLAY',font=bold,fill='white')
 confidence=ans.get('confidence') if ans else None;coverage=rec['target_mask_fraction_in_cell'];events=', '.join(a+': '+b for a,b in rec['events']) or 'no new events'
 d.text((14,690),f"Frame {rec['frame']} ({index+1}/{len(records)})  |  Target: {rec['target']}  |  Region: {region or 'invalid'}  |  Confidence: {confidence}",font=normal,fill='white')
 d.text((14,716),f"Target-class coverage: {coverage*100:.1f}%  |  Selected surface on class: {rec['surface_hits_target_class']}" if coverage is not None else 'Target-class coverage: not scored',font=normal,fill='white')
 d.text((14,742),f"Events: {events[:105]}  |  last planner: {planner_state}",font=small,fill='#ffd988')
 d.text((14,765),'Red: selected grid cell   Green: class mask   Cyan: depth points   Yellow: chosen surface   Orange: last ROS goal (if visible)',font=small,fill='white')
 d.text((14,790),'OFFLINE diagnostic: answers retimestamped; simulated depth cloud; no real-time or flight claim.',font=small,fill='#ffb8b8')
 canvas.save(imgs/f'{index+1:03d}_frame_{rec["frame"]}.png');frames.append(cv2.cvtColor(np.array(canvas),cv2.COLOR_RGB2BGR))
tmp=folder/'comparison_tmp.mp4';writer=cv2.VideoWriter(str(tmp),cv2.VideoWriter_fourcc(*'mp4v'),10,(1280,820));assert writer.isOpened()
for frame in frames:
 for _ in range(10):writer.write(frame)
writer.release();subprocess.run(['ffmpeg','-v','error','-y','-i',str(tmp),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'side_by_side.mp4')],check=True);tmp.unlink();print('rendered',len(frames),'frames:',folder/'side_by_side.mp4')
