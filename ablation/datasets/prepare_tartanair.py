#!/usr/bin/env python3
"""Generate explicitly provisional cell labels from TartanAir semantic masks."""
import argparse, hashlib, io, json, random, zipfile
from pathlib import Path
import numpy as np
from PIL import Image

REGIONS = ('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
TARGETS = {'chair','sofa','bed','table','toilet','sink','fridge','television','lamp','plant','painting','cupboard','stool','seat','coffeecup','coffeepot','coffeemachine','table','gumballmachine'}

def main():
 p=argparse.ArgumentParser(); p.add_argument('--root', default='data/tartanair'); p.add_argument('--step',type=int,default=30); p.add_argument('--per-class',type=int,default=4); p.add_argument('--seed',type=int,default=17); a=p.parse_args()
 if a.step<1 or a.per_class<1: p.error('step and per-class must be positive')
 root=Path(a.root); out=root/'pilot'; out.mkdir(parents=True,exist_ok=True); rows=[]; rng=random.Random(a.seed)
 for env in ('ArchVizTinyHouseDay','AmericanDiner'):
  mapping=json.loads((root/'mappings'/f'{env}.json').read_text())['name_map']
  path=root/'raw'/env/'Data_easy'
  with zipfile.ZipFile(path/'image_lcam_front.zip') as iz, zipfile.ZipFile(path/'seg_lcam_front.zip') as sz:
   names=sorted(n for n in sz.namelist() if n.endswith('_seg.png'))
   candidates=[]
   for n in names[::a.step]:
    mask=np.asarray(Image.open(io.BytesIO(sz.read(n)))); h,w=mask.shape
    img=n.replace('/seg_lcam_front/','/image_lcam_front/').replace('_seg.png','.png')
    if img not in iz.namelist(): raise ValueError(f'missing RGB: {img}')
    for target in sorted(TARGETS & mapping.keys()):
     positive=mask==mapping[target]; count=int(positive.sum())
     if count < 1024: continue
     counts=[int(positive[h*r//3:h*(r+1)//3,w*c//3:w*(c+1)//3].sum()) for r in range(3) for c in range(3)]
     # At least 10% of object pixels AND 128 pixels; ignores tiny boundary slivers.
     cells=[REGIONS[i] for i,x in enumerate(counts) if x>=max(128,count*.10)]
     if not cells: continue
     candidates.append((target,n,img,cells,count,counts))
   rng.shuffle(candidates); counts_by_class={}
   for target,n,img,cells,count,counts in candidates:
    if counts_by_class.get(target,0)>=a.per_class: continue
    counts_by_class[target]=counts_by_class.get(target,0)+1
    parts=Path(img).parts; frame=Path(img).stem.split('_')[0]; traj=parts[2]; stem=f'{env}_{traj}_{frame}'
    image_dir=out/'images'; image_dir.mkdir(exist_ok=True); image=image_dir/(stem+'.png')
    if not image.exists(): image.write_bytes(iz.read(img))
    rows.append({'id':f'{stem}_{target}','image':f'images/{image.name}','target':{'coffeepot':'coffee pot','coffeecup':'coffee cup','coffeemachine':'coffee machine','gumballmachine':'gumball machine'}.get(target,target),'semantic_class':target,
      'expected_regions':cells,'source':'TartanAir-v2','environment':env,'trajectory':traj,
      'mask_path':n,'semantic_class_id':mapping[target],'semantic_pixels':count,'cell_pixel_counts':counts,
      'label_status':'automatic-unreviewed','split':'pilot_house' if env=='ArchVizTinyHouseDay' else 'pilot_diner'})
 with (out/'manifest.jsonl').open('x') as f:
  for row in rows: f.write(json.dumps(row)+'\n')
 print(json.dumps({'cases':len(rows),'by_environment':{e:sum(r['environment']==e for r in rows) for e in ('ArchVizTinyHouseDay','AmericanDiner')},'manifest':str(out/'manifest.jsonl')}))
if __name__=='__main__': main()
