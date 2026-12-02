#!/usr/bin/env python3
"""Render camera-frame overlays from the real ROS replay and mask-based metrics."""
import json,subprocess,sys
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1]; data=root/'data/replay/pilot'; output=root/'data/replay/results'; manifest={r['id']:r for r in map(json.loads,(data/'manifest.jsonl').read_text().splitlines())}; font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18); titlefont=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',21)
regions=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
for seq in (sys.argv[1:] or ['ArchVizTinyHouseDay','AmericanDiner']):
 folder=output/seq; records=json.loads((folder/'ros-results.json').read_text()); frames=[]
 for rec in records:
  info=manifest[rec['id']];arr=np.load(data/'frames'/(rec['id']+'.npz'));mask=arr['mask'];im=Image.open(data/info['image']).convert('RGB');pixels=np.array(im);pixels[mask]=(pixels[mask].astype(float)*.70+np.array([0,255,70])*.30).astype('uint8');im=Image.fromarray(pixels);d=ImageDraw.Draw(im,'RGBA')
  for n in (1,2):d.line((n*640//3,0,n*640//3,640),fill=(255,255,255,210),width=2);d.line((0,n*640//3,640,n*640//3),fill=(255,255,255,210),width=2)
  answer=rec['answer'];region=answer['region'] if answer else None
  if region in regions:
   rr,cc=divmod(regions.index(region),3);d.rectangle((cc*640//3,rr*640//3,(cc+1)*640//3-1,(rr+1)*640//3-1),outline='red',width=4)
  pos=np.array(rec['camera_position']);R=np.array(rec['camera_rotation']);cloud=arr['cloud'];opt=(cloud-pos)@R; valid=(opt[:,2]>.25)&(opt[:,2]<4.)
  for x,y,z in opt[valid][::8]:
   u=int(320+320*x/z);v=int(320+320*y/z)
   if 0<=u<640 and 0<=v<640:d.ellipse((u-1,v-1,u+1,v+1),fill=(60,200,255,200))
  def project(pt):
   q=(np.asarray(pt)-pos)@R
   if q[2]<=.01:return None
   xy=(320+320*q[0]/q[2],320+320*q[1]/q[2]);return xy if 0<=xy[0]<640 and 0<=xy[1]<640 else None
  p=project(rec['selected_surface_world']) if rec['selected_surface_world'] else None
  if p:d.line((p[0]-10,p[1],p[0]+10,p[1]),fill='yellow',width=4);d.line((p[0],p[1]-10,p[0],p[1]+10),fill='yellow',width=4)
  for g in rec['goals']:
   p=project(g)
   if p:d.ellipse((p[0]-9,p[1]-9,p[0]+9,p[1]+9),outline='orange',width=4)
  projected=[project(c) for c in rec['commands']]; projected=[x for x in projected if x]
  if len(projected)>1:d.line(projected,fill=(255,0,255,255),width=4)
  canvas=Image.new('RGB',(1100,640),'#121b26');canvas.paste(im,(0,0));d=ImageDraw.Draw(canvas);lines=[('TartanAir ROS diagnostic replay',titlefont),('Frame %d | target: %s'%(rec['frame'],rec['target']),font),('VLM region: '+(region or 'INVALID / NO CONFIDENCE'),font),('Target class in chosen cell: '+(f"{100*rec['target_mask_fraction_in_cell']:.1f}%" if rec['target_mask_fraction_in_cell'] is not None else 'not scored'),font),('Selected surface on target: '+str(rec['surface_hits_target_class']),font),('ROS gate / planner:',font)]
  lines.extend(((f'{x[0]}: {x[1]}',font) for x in rec['events']));lines+= [('ROS goal: '+('published' if rec['goals'] else 'none'),font),('Planner commands: '+str(len(rec['commands'])),font),('',font),('Green: class mask | Red: selected cell',font),('Cyan: projected depth points',font),('Yellow cross: selected surface',font),('Orange circle: published goal if in view',font),('Magenta: planner commands if visible',font),('',font),('OFFLINE: answers retimestamped',font),('Depth-derived cloud; not actual lidar',font),('3 frames; not real-time flight',font)]
  y=12
  for line,f in lines:d.text((650,y),line,font=f,fill='white');y+=27 if line else 14
  frames.append(cv2.cvtColor(np.array(canvas),cv2.COLOR_RGB2BGR))
 tmp=str(folder/'camera_overlay_tmp.mp4');writer=cv2.VideoWriter(tmp,cv2.VideoWriter_fourcc(*'mp4v'),10,(1100,640));assert writer.isOpened()
 for frame in frames:
  for _ in range(20):writer.write(frame)
 writer.release();subprocess.run(['ffmpeg','-v','error','-y','-i',tmp,'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'camera_overlay.mp4')],check=True);Path(tmp).unlink()
 valid=[r for r in records if r['answer']]; hit=[r for r in records if r['surface_hits_target_class'] is not None];metrics={'frames':len(records),'valid_grid_responses':len(valid),'surface_hits':sum(r['surface_hits_target_class'] is True for r in hit),'surfaces_scored':len(hit),'mean_target_mask_fraction_in_selected_cell':float(np.mean([r['target_mask_fraction_in_cell'] for r in valid if r['target_mask_fraction_in_cell'] is not None])) if valid else None,'ros_goals':sum(len(r['goals']) for r in records),'planner_events':[e[1] for r in records for e in r['events'] if e[0]=='planner'],'responses_meeting_actual_3s':sum(r['freshness_real'] for r in records),'timing_warning':'ROS timestamps reset for offline replay; inference was not timely','pointcloud':'front-depth-derived, stride 4; not Livox'};(folder/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n');print(seq,metrics)
