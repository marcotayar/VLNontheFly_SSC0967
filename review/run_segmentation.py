#!/usr/bin/env python3
"""Run SAM, prompted only by previously selected Grounding DINO boxes."""
import json,time
from pathlib import Path
import numpy as np,torch
from PIL import Image
from transformers import SamModel,SamProcessor
root=Path('/workspace');manifest=root/'data/combined/pilot/manifest.jsonl'
rows={x['id']:x for x in map(json.loads,manifest.read_text().splitlines()) if x.get('dataset') == 'tartanair'}
results=json.loads((root/'review/detector-box-results.json').read_text())
model_id='facebook/sam-vit-base'; revision='70c1a07f894ebb5b307fd9eaaee97b9dfc16068f'
processor=SamProcessor.from_pretrained(model_id,revision=revision)
model=SamModel.from_pretrained(model_id,revision=revision).to('cuda').eval()
outdir=root/'review/sam_masks';outdir.mkdir(exist_ok=True);out=[]
for entry in results:
 row=rows[entry['id']]; box=entry['detector_box']
 if box is None:
  out.append({'id':entry['id'],'status':'hold_no_detector_box','mask_file':None}); print(row['id'],'hold: no selected box',flush=True);continue
 im=Image.open(manifest.parent/row['image']).convert('RGB'); torch.cuda.synchronize(); start=time.perf_counter()
 inputs=processor(images=im,input_boxes=[[box['box_xyxy']]],return_tensors='pt').to('cuda')
 with torch.inference_mode(): output=model(**inputs,multimask_output=True)
 masks=processor.image_processor.post_process_masks(output.pred_masks,inputs['original_sizes'],inputs['reshaped_input_sizes'])[0]
 scores=output.iou_scores[0,0];best=int(torch.argmax(scores).item()); mask=masks[0,best].detach().cpu().numpy().astype(np.uint8)
 torch.cuda.synchronize(); elapsed=time.perf_counter()-start
 path=outdir/(row['id']+'.png');Image.fromarray(mask*255).save(path)
 out.append({'id':row['id'],'status':'segmented','mask_file':str(path.relative_to(root)),'box_xyxy':box['box_xyxy'],'scores':scores.detach().cpu().tolist(),'selected_index':best,'mask_pixels':int(mask.sum()),'elapsed_seconds':elapsed})
 print(row['id'],'pixels',int(mask.sum()),'seconds',round(elapsed,2),flush=True)
(root/'review/segmentation-predictions.json').write_text(json.dumps({'model':model_id,'revision':revision,'device':torch.cuda.get_device_name(0),'selection':'highest SAM predicted IoU, no segmentation confidence threshold','cases':out},indent=2)+'\n')
