#!/usr/bin/env python3
"""Render only captured planner spline samples onto the corresponding camera images."""
import io,json,subprocess,zipfile
from pathlib import Path
import numpy as np,cv2
from PIL import Image
root=Path(__file__).resolve().parents[1]; output=root/'data/presentation';output.mkdir(parents=True,exist_ok=True)
sequences=[('ArchVizTinyHouseDay-path','fridge-planned-path', 'data/replay/pilot/frames'),('AmericanDiner-seat10-hold','seat-planned-path-held-input','data/replay/pilot/frames-seat10')]
notes={}
for seq,name,framedir in sequences:
 folder=root/'data/replay/results'/seq;records=json.loads((folder/'ros-results.json').read_text());video_frames=[]; counts=[]; active_paths=[]
 for rec in records:
  # Image paths are relative to the common pilot folder.
  image=np.array(Image.open(root/'data/replay/pilot'/rec['image']).convert('RGB'));image=cv2.cvtColor(image,cv2.COLOR_RGB2BGR);base=image.copy()
  env=rec['id'].split('_')[0]; traj=rec['id'].split('_')[1];frame=rec['frame'];basepath=f'{env}/Data_easy/{traj}'
  with zipfile.ZipFile(root/'data/tartanair/raw'/env/'Data_easy/depth_lcam_front.zip') as z:packed=z.read(f'{basepath}/depth_lcam_front/{frame:06d}_lcam_front_depth.png')
  depth=cv2.imdecode(np.frombuffer(packed,np.uint8),cv2.IMREAD_UNCHANGED).view('<f4').squeeze();pos=np.array(rec['camera_position']);rot=np.array(rec['camera_rotation']);shown=0
  if rec.get('debug_paths'):active_paths=rec['debug_paths']
  terminal=any(kind=='planner' and (value.startswith('failed:') or value.startswith('rejected:') or value=='reached') for kind,value in rec['events'])
  if terminal and not rec.get('debug_paths'):active_paths=[]
  for path in active_paths:
   pts=(np.array(path)-pos)@rot;segments=[];run=[]
   for x,y,z in pts:
    valid=False
    if z>.10:
     u=int(round(320+320*x/z));v=int(round(320+320*y/z))
     if 0<=u<640 and 0<=v<640 and np.isfinite(depth[v,u]) and z<=float(depth[v,u])+.10:valid=True
    if valid:run.append((u,v));shown+=1
    else:
     if len(run)>1:segments.append(run)
     run=[]
   if len(run)>1:segments.append(run)
   for run in segments:
    line=np.array(run,np.int32).reshape(-1,1,2);cv2.polylines(image,[line],False,(245,220,190),9,cv2.LINE_AA);cv2.polylines(image,[line],False,(210,110,15),5,cv2.LINE_AA)
    # A dot marks the final visible sample; it is not necessarily the goal.
    cv2.circle(image,run[-1],6,(210,110,15),-1,cv2.LINE_AA);cv2.circle(image,run[-1],6,(255,245,230),2,cv2.LINE_AA)
  if terminal:active_paths=[]
  counts.append({'frame':frame,'paths_computed':len(rec.get('debug_paths',[])),'visible_samples':shown,'planner_events':rec['events']})
  # Slow the short dataset sequence for review; one source frame per second.
  video_frames.extend([image]*10)
 tmp=output/(name+'-tmp.mp4');writer=cv2.VideoWriter(str(tmp),cv2.VideoWriter_fourcc(*'mp4v'),10,(640,640));assert writer.isOpened()
 for frame in video_frames:writer.write(frame)
 writer.release();subprocess.run(['ffmpeg','-v','error','-y','-i',str(tmp),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(output/(name+'.mp4'))],check=True);tmp.unlink();notes[name]=counts
 print(name,'source frames',len(records),'plans',sum(x['paths_computed'] for x in counts),'visible path samples',sum(x['visible_samples'] for x in counts))
(output/'planned-path-frames.json').write_text(json.dumps(notes,indent=2)+'\n')
