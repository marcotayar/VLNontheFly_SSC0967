#!/usr/bin/env python3
"""Render recorded point-vehicle tracking from above; no synthetic camera imagery."""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / 'data/replay/results/ArchVizTinyHouseDay-fridge-kinematic/result.json'
FRAME = ROOT / 'data/replay/pilot/frames-house-continuous/ArchVizTinyHouseDay_P005_000005_fridge.npz'
OUT = ROOT / 'data/presentation/house-kinematic-tracking.mp4'
FONT = Path('/home/hipolito/.config/Ultralytics/Arial.ttf')


def main():
    result = json.loads(RESULT.read_text())
    trace = [t for t in result['trace'] if t['command'] is not None]
    if not trace or not result['paths'] or not any(x['status'] == 'reached' for x in result['events']):
        raise ValueError('Expected a recorded path, command trace, and reached status')
    plan = np.array(result['paths'][0]); positions = np.array([t['position'] for t in trace]); times = np.array([t['time_s'] for t in trace]); times -= times[0]
    scene = np.load(FRAME); cloud = scene['cloud']; goal = np.array(result['goal'])
    center = (plan[:, :2].min(axis=0) + plan[:, :2].max(axis=0)) / 2
    height_m = max(1.2, (np.ptp(plan[:, 1]) + .6), (np.ptp(plan[:, 0]) + .6) * 540/1120)
    scale = 540/height_m
    def xy(p):
        return (int(round(640 + (p[0]-center[0])*scale)), int(round(365 - (p[1]-center[1])*scale)))
    title_font = ImageFont.truetype(str(FONT), 26) if FONT.exists() else ImageFont.load_default()
    legend_font = ImageFont.truetype(str(FONT), 19) if FONT.exists() else ImageFont.load_default()
    background = Image.new('RGB', (1280, 720), (249, 251, 254)); d = ImageDraw.Draw(background)
    d.text((40, 24), 'KINEMATIC SIMULATION', font=title_font, fill=(22, 55, 92))
    d.text((40, 60), 'Top view · frozen sensor data', font=legend_font, fill=(79, 104, 128))
    for p in cloud[::3]:
        x, y = xy(p)
        if 30 <= x < 1250 and 105 <= y < 625: d.ellipse((x-1, y-1, x+1, y+1), fill=(219, 225, 232))
    # Plan is a sampled B-spline in world coordinates, not executed motion.
    d.line([xy(p) for p in plan], fill=(145, 196, 232), width=10, joint='curve')
    gx, gy = xy(goal); d.ellipse((gx-9, gy-9, gx+9, gy+9), outline=(32, 104, 173), width=3)
    d.line((40, 667, 80, 667), fill=(145, 196, 232), width=7); d.text((90, 655), 'Planned path', font=legend_font, fill=(45, 68, 91))
    d.line((280, 667, 320, 667), fill=(21, 91, 170), width=7); d.text((330, 655), 'Simulated motion', font=legend_font, fill=(45, 68, 91))
    d.ellipse((544, 658, 562, 676), outline=(32, 104, 173), width=3); d.text((573, 655), 'Goal', font=legend_font, fill=(45, 68, 91))
    d.text((1004, 655), 'No real flight', font=legend_font, fill=(79, 104, 128))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fps = 24; duration = float(times[-1]); count = int((duration + 1.5) * fps)
    tmp = OUT.with_suffix('.tmp.mp4')
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*'mp4v'), fps, (1280, 720))
    if not writer.isOpened(): raise RuntimeError('Could not open video writer')
    try:
        for i in range(count):
            t = min(max(i/fps - .5, 0), duration)
            position = np.array([np.interp(t, times, positions[:, j]) for j in range(3)])
            trail = positions[times <= t]
            image = background.copy(); d = ImageDraw.Draw(image)
            pts = [xy(p) for p in trail] + [xy(position)]
            if len(pts) > 1: d.line(pts, fill=(21, 91, 170), width=6, joint='curve')
            px, py = xy(position); d.ellipse((px-12, py-12, px+12, py+12), fill=(21, 91, 170), outline='white', width=3)
            writer.write(cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp), '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUT)], check=True)
    tmp.unlink()
    print(f'{OUT}: {count} frames, {duration:.2f} s recorded motion, 24 fps')


if __name__ == '__main__': main()
