#!/usr/bin/env python3
"""Render recorded FP16 predictions against the dataset's available annotations."""
import io, json, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'data/combined/pilot/manifest.jsonl'
RESULT=ROOT/'ablation/results/study-gate-freshness/4b-fp16.jsonl'
OUT=ROOT/'review'
REGIONS=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
rows=[json.loads(s) for s in MANIFEST.read_text().splitlines()]
preds={x['id']:x for x in map(json.loads, RESULT.read_text().splitlines()) if x['type']=='prediction'}
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',13)
for dataset in ('tartanair','aerialvg'):
    subset=[r for r in rows if r['dataset']==dataset]
    tiles=[]
    for row in subset:
        pred=preds[row['id']]
        im=Image.open(MANIFEST.parent/row['image']).convert('RGB')
        w,h=im.size
        if dataset=='tartanair':
            zpath=ROOT/'data/tartanair/raw'/row['environment']/'Data_easy/seg_lcam_front.zip'
            with zipfile.ZipFile(zpath) as z:
                mask=np.array(Image.open(io.BytesIO(z.read(row['mask_path']))))==row['semantic_class_id']
            a=np.array(im); a[mask]=(a[mask].astype(float)*.55+np.array([0,255,100])*.45).astype('uint8'); im=Image.fromarray(a)
        draw=ImageDraw.Draw(im,'RGBA')
        answer=pred.get('answer') or {}; region=answer.get('region')
        if region=='MIDDLE-CENTER': region='CENTER'
        if region in REGIONS:
            idx=REGIONS.index(region); r,c=divmod(idx,3)
            draw.rectangle((c*w//3,r*h//3,(c+1)*w//3-1,(r+1)*h//3-1),outline=(255,40,40,255),width=5)
        for k in (1,2):
            draw.line((k*w//3,0,k*w//3,h),fill=(255,255,255,230),width=2)
            draw.line((0,k*h//3,w,k*h//3),fill=(255,255,255,230),width=2)
        if dataset=='aerialvg':
            ow,oh=row['original_dimensions']
            for x1,y1,x2,y2 in row['boxes_xyxy']:
                draw.rectangle((x1*w/ow,y1*h/oh,x2*w/ow,y2*h/oh),outline=(0,255,100,255),width=3)
        im.thumbnail((420,420))
        tile=Image.new('RGB',(440,510),'#181818'); tile.paste(im,((440-im.width)//2,0))
        d=ImageDraw.Draw(tile); y=425
        for text in (row['id'][:48], f"target: {row['target']}", f"prediction: {region} | provisional match: {pred['correct']}",f"label: {', '.join(row['expected_regions'])}"):
            d.text((8,y),text,font=small,fill='white'); y+=20
        tiles.append(tile)
    sheet=Image.new('RGB',(440*2,510*((len(tiles)+1)//2)),'#181818')
    for i,t in enumerate(tiles): sheet.paste(t,((i%2)*440,(i//2)*510))
    sheet.save(OUT/f'{dataset}-4b-fp16-review.jpg',quality=93)
    print(dataset, len(tiles))
