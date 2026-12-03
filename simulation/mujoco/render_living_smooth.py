#!/usr/bin/env python3
"""Rerender an actual simulated run at interpolated camera poses (not new observations)."""
import argparse
import json
import math
import subprocess
from pathlib import Path
import cv2
import mujoco
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
import run_living

ROOT=Path('/workspace')
OPTICAL=np.array([[0.,0.,1.],[-1.,0.,0.],[0.,-1.,0.]])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('run');ap.add_argument('output');ap.add_argument('--fps',type=int,default=24);args=ap.parse_args()
    source=ROOT/'data/mujoco'/args.run
    r=json.loads((source/'result.json').read_text()); frames=r['frame_poses']; path=np.array(r['paths'][0]); events=r['events']
    start=max(frames[0]['time_s'],next(e['time_s'] for e in events if e.get('status')=='accepted')-.4)
    end=min(frames[-1]['time_s'],next(e['time_s'] for e in events if e.get('status')=='reached'))
    timestamps=np.array([p['time_s'] for p in frames]); positions=np.array([p['position'] for p in frames]);qs=np.array([p['quaternion_wxyz'] for p in frames]);rotations=Rotation.from_quat(qs[:,[1,2,3,0]]);slerp=Slerp(timestamps,rotations)
    model=mujoco.MjModel.from_xml_string(run_living.XML.replace('offwidth="480" offheight="480"','offwidth="640" offheight="640"'));data=mujoco.MjData(model);renderer=mujoco.Renderer(model,height=640,width=640)
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','640x640','-framerate',str(args.fps),'-i','-','-c:v','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],stdin=subprocess.PIPE)
    count=0
    try:
        for t in np.arange(start,end,1/args.fps):
            pos=np.array([np.interp(t,timestamps,positions[:,i]) for i in range(3)]);rot=slerp([t])[0];q=rot.as_quat();data.qpos[:3]=pos;data.qpos[3:7]=q[[3,0,1,2]];mujoco.mj_forward(model,data)
            renderer.update_scene(data,camera='front');img=renderer.render().copy()
            if t>=next(e['time_s'] for e in events if e.get('status')=='accepted'):
                pts=(path-pos)@(rot.as_matrix()@OPTICAL);runs=[];line=[]
                for x,y,z in pts:
                    if z>.1:
                        u=round(320+320*x/z);v=round(320+320*y/z)
                        if 0<=u<640 and 0<=v<640:line.append((u,v));continue
                    if len(line)>1:runs.append(line)
                    line=[]
                if len(line)>1:runs.append(line)
                for line in runs:
                    pol=np.array(line,np.int32).reshape(-1,1,2);cv2.polylines(img,[pol],False,(215,235,255),8,cv2.LINE_AA);cv2.polylines(img,[pol],False,(20,105,220),5,cv2.LINE_AA)
            proc.stdin.write(np.ascontiguousarray(img).tobytes());count+=1
    finally:
        proc.stdin.close();code=proc.wait();renderer.close()
    if code:raise RuntimeError(f'ffmpeg failed: {code}')
    print(json.dumps({'output':str(output),'frames':count,'fps':args.fps,'source_camera_poses':len(frames),'method':'simulated camera poses interpolated from recorded run; no new observations; planned path projected without occlusion test'}))
if __name__=='__main__':main()
