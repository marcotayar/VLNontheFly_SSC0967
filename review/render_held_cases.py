#!/usr/bin/env python3
"""Render all detector boxes for held cases, including explanatory overlap scores."""
import io,json,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
manifest=ROOT/'data/combined/pilot/manifest.jsonl'
rows={r['id']:r for r in map(json.loads,manifest.read_text().splitlines()) if r['dataset']=='tartanair'}
det={x['id']:x for x in json.loads((ROOT/'review/detector-predictions.json').read_text())['cases']}
results=json.loads((ROOT/'review/detector-box-results.json').read_text())
names=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',21); small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
colors=['#00e8ff','#ff8c00','#ff36e8','#ffff00','#79ff30']; tiles=[]
out=ROOT/'review/held_samples';out.mkdir(exist_ok=True)
for item in results:
 if item['detector_box'] is not None: continue
 row=rows[item['id']]; d=det[item['id']]; env=row['environment']; path=ROOT/'data/tartanair/raw'/env/'Data_easy/seg_lcam_front.zip'
 with zipfile.ZipFile(path) as z: mask=np.array(Image.open(io.BytesIO(z.read(row['mask_path']))))==row['semantic_class_id']
 im=Image.open(manifest.parent/row['image']).convert('RGB'); pix=np.array(im);pix[mask]=(pix[mask]*.48+np.array([25,255,80])*.52).astype('uint8');im=Image.fromarray(pix)
 draw=ImageDraw.Draw(im); idx=names.index(item['predicted_cell']);rr,cc=divmod(idx,3); cell=(cc*640//3,rr*640//3,(cc+1)*640//3,(rr+1)*640//3)
 for n in (1,2):draw.line((n*640//3,0,n*640//3,640),fill='white',width=2);draw.line((0,n*640//3,640,n*640//3),fill='white',width=2)
 draw.rectangle(cell,outline='red',width=5)
 details=[]
 for j,b in enumerate(d['boxes']):
  x1,y1,x2,y2=b['box_xyxy']; x1,y1,x2,y2=map(float,(x1,y1,x2,y2)); area=(x2-x1)*(y2-y1);overlap=max(0,min(x2,cell[2])-max(x1,cell[0]))*max(0,min(y2,cell[3])-max(y1,cell[1]));fraction=overlap/area if area else 0
  color=colors[j%len(colors)];draw.rectangle((x1,y1,x2,y2),outline=color,width=4); label=f'{j+1}: {b["score"]:.3f}'; tx=max(0,min(int(x1),540));ty=max(0,int(y1)-22); draw.rectangle((tx,ty,tx+100,ty+23),fill='black');draw.text((tx+2,ty+2),label,font=small,fill=color)
  details.append(f'Box {j+1}: score {b["score"]:.3f}, cell overlap {fraction*100:.1f}% ({overlap:.0f} px)')
 canvas=Image.new('RGB',(680,805),'#101820');canvas.paste(im,(20,5));draw=ImageDraw.Draw(canvas)
 title=f'{row["target"]} — {item["predicted_cell"]}';draw.text((20,655),title,font=font,fill='white')
 draw.text((20,687),'Red: chosen cell | Green: target class mask',font=small,fill='white')
 for j,t in enumerate(details[:4]):draw.text((20,712+j*21),t,font=small,fill=colors[j%len(colors)])
 draw.text((20,785),'Hold: box overlap < 10% or < 128 pixels',font=small,fill='white')
 name=f'{env}_{row["trajectory"]}_{Path(row["mask_path"]).name[:6]}_{row["semantic_class"]}.png'
 canvas.save(out/name);tiles.append(canvas);print(name)
sheet=Image.new('RGB',(1360,1610),'black')
for i,im in enumerate(tiles):sheet.paste(im,((i%2)*680,(i//2)*805))
sheet.save(out/'four-held-samples.jpg',quality=95)
