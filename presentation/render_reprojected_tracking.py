#!/usr/bin/env python3
"""Illustrative first-person reprojection of a recorded kinematic test.

A single RGB-D image is warped into novel views along the simulated positions.
Holes are inpainted; this is not a simulator sensor, flight or validation.
"""
import io
import json
import subprocess
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / 'data/replay/results/ArchVizTinyHouseDay-fridge-kinematic/result.json'
FRAME = ROOT / 'data/replay/pilot/frames-house-continuous/ArchVizTinyHouseDay_P005_000005_fridge.npz'
DATA = ROOT / 'data/tartanair/raw/ArchVizTinyHouseDay/Data_easy'
OUT = ROOT / 'data/presentation/house-reprojected-simulation.mp4'
FONT = Path('/home/hipolito/.config/Ultralytics/Arial.ttf')
BASE = 'ArchVizTinyHouseDay/Data_easy/P005'


def main():
    result = json.loads(RESULT.read_text())
    trace = [r for r in result['trace'] if r['command'] is not None]
    if not trace or not result['paths']:
        raise ValueError('Missing recorded motion or planned path')
    frame = np.load(FRAME); origin = frame['position']; rotation = frame['camera_R']; plan = np.array(result['paths'][0])
    positions = np.array([t['position'] for t in trace]); times = np.array([t['time_s'] for t in trace]); times -= times[0]
    with zipfile.ZipFile(DATA/'image_lcam_front.zip') as z:
        image = cv2.imdecode(np.frombuffer(z.read(f'{BASE}/image_lcam_front/000005_lcam_front.png'), np.uint8), cv2.IMREAD_COLOR)
    with zipfile.ZipFile(DATA/'depth_lcam_front.zip') as z:
        depth = cv2.imdecode(np.frombuffer(z.read(f'{BASE}/depth_lcam_front/000005_lcam_front_depth.png'), np.uint8), cv2.IMREAD_UNCHANGED).view('<f4').squeeze()
    yy, xx = np.indices(depth.shape); valid = np.isfinite(depth) & (depth > .1) & (depth < 30)
    z = depth[valid]; optical = np.column_stack(((xx[valid]-320)*z/320, (yy[valid]-320)*z/320, z)); colors = image[valid]
    times_out = np.arange(0, times[-1]+1e-6, 1/24); tmp = OUT.with_suffix('.tmp.mp4'); OUT.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*'mp4v'), 24, (640, 640))
    if not writer.isOpened(): raise RuntimeError('Could not open video writer')
    fractions = []
    try:
        for t in times_out:
            pos = np.array([np.interp(t, times, positions[:, j]) for j in range(3)])
            pts = optical - (pos-origin) @ rotation
            good = pts[:,2] > .1; pts = pts[good]; rgb = colors[good]
            u = np.rint(320+320*pts[:,0]/pts[:,2]).astype(int); v = np.rint(320+320*pts[:,1]/pts[:,2]).astype(int)
            inside = (u>=0)&(u<640)&(v>=0)&(v<640); u=u[inside];v=v[inside];z2=pts[inside,2];rgb=rgb[inside]
            # Far-to-near assignment yields a z-buffer for integer pixel hits.
            order = np.argsort(z2)[::-1]; u=u[order];v=v[order];z2=z2[order];rgb=rgb[order]
            canvas = np.zeros((640,640,3),np.uint8); canvas[v,u] = rgb
            filled = np.zeros((640,640),np.uint8); filled[v,u] = 255
            zmap = np.full((640,640), np.inf, np.float32); zmap[v,u] = z2
            fractions.append(float(np.mean(filled>0)))
            # Small cracks from forward projection only; large disocclusions stay visible.
            small = cv2.morphologyEx(filled, cv2.MORPH_CLOSE, np.ones((3,3),np.uint8))
            canvas = cv2.inpaint(canvas, cv2.subtract(small,filled), 2, cv2.INPAINT_TELEA)
            xyz = (plan-pos) @ rotation; run=[]; runs=[]
            for x,y,zp in xyz:
                good=False
                if zp>.12:
                    pu,pv=round(320+320*x/zp),round(320+320*y/zp)
                    good=0<=pu<640 and 0<=pv<640 and zp<=zmap[pv,pu]+.12
                if good: run.append((pu,pv))
                else:
                    if len(run)>1:runs.append(run)
                    run=[]
            if len(run)>1:runs.append(run)
            for run in runs:
                line=np.array(run,np.int32).reshape(-1,1,2)
                cv2.polylines(canvas,[line],False,(245,220,190),7,cv2.LINE_AA);cv2.polylines(canvas,[line],False,(210,110,15),4,cv2.LINE_AA)
            # In-frame qualifier prevents mistaking this reconstruction for simulator output.
            pil=Image.fromarray(cv2.cvtColor(canvas,cv2.COLOR_BGR2RGB));d=ImageDraw.Draw(pil)
            font=ImageFont.truetype(str(FONT),18) if FONT.exists() else ImageFont.load_default()
            d.rounded_rectangle((12,12,318,42),radius=6,fill=(12,31,51));d.text((21,18),'SIMULATED VIEW · RGB-D WARP',font=font,fill=(255,255,255))
            writer.write(cv2.cvtColor(np.array(pil),cv2.COLOR_RGB2BGR))
    finally: writer.release()
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(tmp),'-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(OUT)],check=True);tmp.unlink()
    print('frames',len(times_out),'original projected pixels median',round(float(np.median(fractions))*100,1),'percent; min',round(min(fractions)*100,1),'percent')

if __name__=='__main__': main()
