"""Render captured MuJoCo onboard frames with the ROS planned path overlay.

This is a simulated force-driven sphere with scripted grid selection, not a
physical drone or VLM-generated run. Paths are 3D projections, not occlusion tests.
"""
import json
import math
import subprocess
from pathlib import Path
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'data/mujoco/house-pipeline';OUT=ROOT/'data/presentation/mujoco-house-planner.mp4'

def main():
    r=json.loads((SOURCE/'result.json').read_text());trace=r['trace'];n=r['frames']
    if not r['paths'] or len(trace)!=n:raise ValueError('expected one trace sample per captured frame and a captured path')
    plan=np.asarray(r['paths'][0]);accepted=next(x['time_s'] for x in r['events'] if x.get('status')=='accepted');terminal=next(x['time_s'] for x in r['events'] if x.get('status')=='reached' or x.get('status','').startswith(('failed:','rejected:')))
    f=320/(2*math.tan(math.radians(90)/2));body=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]]);optical=np.array([[0.,0.,1.],[-1.,0.,0.],[0.,-1.,0.]])
    R=body@optical;tmp=OUT.with_suffix('.tmp.mp4');OUT.parent.mkdir(parents=True,exist_ok=True)
    w=cv2.VideoWriter(str(tmp),cv2.VideoWriter_fourcc(*'mp4v'),10,(320,320))
    if not w.isOpened():raise RuntimeError('video writer unavailable')
    visible=0
    try:
        for i,item in enumerate(trace):
            image=cv2.imread(str(SOURCE/f'frame-{i:04d}.png'))
            if image is None or image.shape[:2]!=(320,320):raise ValueError(f'bad frame {i}')
            if accepted<=item['time_s']<terminal:
                points=(plan-np.asarray(item['position']))@R;run=[];runs=[]
                for x,y,z in points:
                    if z>.1:
                        u=int(round(160+f*x/z));v=int(round(160+f*y/z))
                        if 0<=u<320 and 0<=v<320:run.append((u,v));continue
                    if len(run)>1:runs.append(run)
                    run=[]
                if len(run)>1:runs.append(run)
                for line in runs:
                    pts=np.asarray(line,np.int32).reshape(-1,1,2);cv2.polylines(image,[pts],False,(245,220,190),7,cv2.LINE_AA);cv2.polylines(image,[pts],False,(210,110,15),4,cv2.LINE_AA)
                    cv2.circle(image,line[-1],4,(210,110,15),-1,cv2.LINE_AA);visible+=1
            w.write(image)
    finally:w.release()
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(tmp),'-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(OUT)],check=True);tmp.unlink()
    print(f'{n} recorded images, {visible} frames with visible planned path, output {OUT}')

if __name__=='__main__':main()
