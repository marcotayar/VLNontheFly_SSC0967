#!/usr/bin/env python3
"""Convert the authors' ODVG grounding records to provisional 3x3 labels."""
import argparse, hashlib, json, shutil
from pathlib import Path
from PIL import Image
R=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
p=argparse.ArgumentParser(); p.add_argument('--annotations',required=True); p.add_argument('--images',required=True); p.add_argument('--output',required=True); p.add_argument('--limit',type=int,default=100); a=p.parse_args()
if a.limit<1: p.error('--limit must be positive')
root=Path(a.images).resolve(); out=Path(a.output); out.mkdir(parents=True,exist_ok=True); (out/'images').mkdir(exist_ok=True)
rows=[]
for line_no,line in enumerate(Path(a.annotations).read_text().splitlines(),1):
 if not line.strip(): continue
 data=json.loads(line); src=(root/data['filename']).resolve()
 if not src.is_relative_to(root): raise ValueError('image path outside root')
 if not src.is_file(): raise FileNotFoundError(src)
 with Image.open(src) as im: w,h=im.size
 groups={}
 for region in data['grounding']['regions']: groups.setdefault(region['phrase'], []).append(region['bbox'])
 for j,(phrase,boxes) in enumerate(groups.items()):
  all_cells=set(); all_boxes=[]
  for bbox in boxes:
   x1,y1,x2,y2=map(float,bbox)
   if not (0<=x1<x2<=w and 0<=y1<y2<=h): raise ValueError(f'Unexpected bbox format at line {line_no}: {bbox}; expected absolute xyxy')
   areas=[max(0,min(x2,(c+1)*w/3)-max(x1,c*w/3))*max(0,min(y2,(r+1)*h/3)-max(y1,r*h/3)) for r in range(3) for c in range(3)]
   all_cells.update(R[i] for i,area in enumerate(areas) if area >= .10*(x2-x1)*(y2-y1))
   all_boxes.append([x1,y1,x2,y2])
  cells=[x for x in R if x in all_cells]
  dest='images/'+hashlib.sha256(str(src).encode()).hexdigest()[:20]+src.suffix.lower()
  if not (out/dest).exists(): shutil.copyfile(src,out/dest)
  rows.append({'id':f'aerialvg-{line_no}-{j}','image':dest,'target':phrase,'expected_regions':cells,
               'boxes_xyxy':all_boxes,'caption':data['grounding'].get('caption'),'source_filename':data['filename'],
               'source':'AerialVG','label_status':'automatic-unreviewed'})
  if len(rows)>=a.limit: break
 if len(rows)>=a.limit: break
with (out/'manifest.jsonl').open('x') as f:
 for row in rows: f.write(json.dumps(row,ensure_ascii=False)+'\n')
print(f'Converted {len(rows)} provisional cases; inspect examples before using them as ground truth.')
