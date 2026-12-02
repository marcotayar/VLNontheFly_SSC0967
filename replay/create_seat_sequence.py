#!/usr/bin/env python3
"""Materialize the ten source RGB frames and reproducible manifest from a local archive."""
import json,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'data/replay/pilot';images=out/'images';images.mkdir(parents=True,exist_ok=True);env='AmericanDiner';traj='P005';manifest=out/'seat-10frames.jsonl';rows=[]
with zipfile.ZipFile(root/f'data/tartanair/raw/{env}/Data_easy/image_lcam_front.zip') as z:
 for frame in range(195,205):
  name=f'{env}_{traj}_{frame:06d}.png';data=z.read(f'{env}/Data_easy/{traj}/image_lcam_front/{frame:06d}_lcam_front.png');dest=images/name
  if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(f'existing image differs: {dest}')
  if not dest.exists():dest.write_bytes(data)
  rows.append({'id':f'{env}_{traj}_{frame:06d}_seat','image':f'images/{name}','target':'seat','environment':env,'trajectory':traj,'frame':frame,'semantic_class_id':175})
content=''.join(json.dumps(x)+'\n' for x in rows)
if manifest.exists() and manifest.read_text()!=content:raise FileExistsError(f'existing manifest differs: {manifest}')
if not manifest.exists():manifest.write_text(content)
print(f'{len(rows)} frames: {manifest}')
