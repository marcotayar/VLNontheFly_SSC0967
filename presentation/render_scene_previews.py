#!/usr/bin/env python3
"""Render unannotated TartanAir camera streams as scene-selection previews."""
import argparse
import json
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/tartanair/raw'
OUT = ROOT / 'data/presentation/scene-previews'
PATTERN = re.compile(r'^([^/]+)/Data_easy/(P\d+)/image_lcam_front/(\d+)_lcam_front\.png$')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fps', type=int, default=10)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = []
    for folder in sorted(DATA.glob('*/Data_easy')):
        archive = folder / 'image_lcam_front.zip'
        if not archive.exists():
            continue
        with zipfile.ZipFile(archive) as z:
            sequences = {}
            for name in z.namelist():
                m = PATTERN.match(name)
                if m and m.group(1) == folder.parent.name:
                    sequences.setdefault(m.group(2), []).append((int(m.group(3)), name))
            for sequence, items in sorted(sequences.items()):
                items.sort()
                destination = OUT / f'{folder.parent.name}-{sequence}.mp4'
                command = ['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(args.fps), '-vcodec', 'png', '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(destination)]
                proc = subprocess.Popen(command, stdin=subprocess.PIPE)
                try:
                    for _, name in items:
                        proc.stdin.write(z.read(name))
                    proc.stdin.close()
                    if proc.wait() != 0:
                        raise RuntimeError(f'ffmpeg failed for {destination}')
                except BaseException:
                    proc.kill()
                    proc.wait()
                    raise
                inventory.append({'scene': folder.parent.name, 'sequence': sequence, 'frames': len(items), 'first_frame': items[0][0], 'last_frame': items[-1][0], 'fps': args.fps, 'duration_seconds': len(items) / args.fps, 'video': destination.name})
                print(destination.name, len(items), flush=True)
    (OUT / 'inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')


if __name__ == '__main__':
    main()
