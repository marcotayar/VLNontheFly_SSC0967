#!/usr/bin/env python3
import json,io,zipfile,sys
from pathlib import Path
from types import SimpleNamespace
import cv2,numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'mira_vln/scripts'))
from projection import REGIONS,rotation
rows=[json.loads(x) for x in (ROOT/'data/combined/pilot/manifest.jsonl').read_text().splitlines() if 'tartanair-' in x]
geo={x['id']:x for x in json.loads((ROOT/'review/tartanair-offline-geometry.json').read_text())}; align={x['id']:x for x in json.loads((ROOT/'review/alignment-results.json').read_text())}
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15); tiles=[]
for row in rows:
 g=geo[row['id']]; a=align[row['id']]; env=row['environment']; t=g['frame']; base=f'{env}/Data_easy/{row["trajectory"]}'; folder=ROOT/'data/tartanair/raw'/env/'Data_easy'
 im=Image.open(ROOT/'data/combined/pilot'/row['image']).convert('RGB')
 with zipfile.ZipFile(folder/'seg_lcam_front.zip') as z: mask=np.array(Image.open(io.BytesIO(z.read(row['mask_path']))))==row['semantic_class_id']
 pixels=np.array(im); pixels[mask]=(pixels[mask].astype(float)*.55+np.array([0,255,80])*.45).astype('uint8'); im=Image.fromarray(pixels); d=ImageDraw.Draw(im)
 for i in (1,2): d.line((i*640//3,0,i*640//3,640),fill='white',width=2); d.line((0,i*640//3,640,i*640//3),fill='white',width=2)
 idx=REGIONS.index(g['region']); r,c=divmod(idx,3); d.rectangle((c*640//3,r*640//3,(c+1)*640//3-1,(r+1)*640//3-1),outline='red',width=5)
 x,y=a['surface_pixel_xy']; d.line((x-14,y,x+14,y),fill='yellow',width=4); d.line((x,y-14,x,y+14),fill='yellow',width=4)
 im=im.resize((420,420)); tile=Image.new('RGB',(440,500),'#151515');tile.paste(im,(10,0));d=ImageDraw.Draw(tile)
 for i,s in enumerate([f"{env} {row['trajectory']} frame {t}: {row['target']}",f"Predicted {g['region']}; surface belongs to target mask: {a['surface_hits_target_class']}",f"Candidate goal: {'computed' if g['candidate_goal_enu_m'] else 'held: within standoff'}"]):d.text((7,426+i*22),s,font=font,fill='white')
 tiles.append(tile)
sheet=Image.new('RGB',(880,2000),'black')
for i,t in enumerate(tiles):sheet.paste(t,((i%2)*440,(i//2)*500))
sheet.save(ROOT/'review/tartanair-selected-surfaces.jpg',quality=94)
