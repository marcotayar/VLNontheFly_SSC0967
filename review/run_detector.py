#!/usr/bin/env python3
"""Grounding DINO on the eight existing TartanAir samples; detector only."""
import json,time
from pathlib import Path
import torch
from PIL import Image
from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection,GroundingDinoConfig
from huggingface_hub import hf_hub_download
root=Path('/workspace'); mf=root/'data/combined/pilot/manifest.jsonl'
rows=[json.loads(s) for s in mf.read_text().splitlines() if 'tartanair-' in s]
model_id='IDEA-Research/grounding-dino-tiny'; revision='a2bb814dd30d776dcf7e30523b00659f4f141c71'
config_data=json.loads(Path(hf_hub_download(model_id, 'config.json', revision=revision)).read_text())
for key,typ in GroundingDinoConfig.__annotations__.items():
 if typ is float and key in config_data and type(config_data[key]) is int: config_data[key]=float(config_data[key])
config=GroundingDinoConfig(**config_data)
processor=AutoProcessor.from_pretrained(model_id,revision=revision,config=config)
model=AutoModelForZeroShotObjectDetection.from_pretrained(model_id,revision=revision,config=config).to('cuda').eval()
out=[]
for row in rows:
 im=Image.open(mf.parent/row['image']).convert('RGB'); prompt=row['target'].strip().lower()+'.'
 torch.cuda.synchronize(); start=time.perf_counter()
 inputs=processor(images=im,text=prompt,return_tensors='pt').to('cuda')
 with torch.inference_mode(): result=model(**inputs)
 post=processor.post_process_grounded_object_detection(result,inputs.input_ids,threshold=.30,text_threshold=.25,target_sizes=[(im.height,im.width)])[0]
 torch.cuda.synchronize(); elapsed=time.perf_counter()-start
 boxes=[{'box_xyxy':[float(x) for x in b], 'score':float(s), 'label':str(l)} for b,s,l in zip(post['boxes'].cpu().tolist(),post['scores'].cpu().tolist(),post['text_labels'])]
 out.append({'id':row['id'],'prompt':prompt,'boxes':boxes,'elapsed_seconds':elapsed})
 print(row['id'],len(boxes),'boxes',round(elapsed,2),'seconds',flush=True)
(root/'review/detector-predictions.json').write_text(json.dumps({'model':model_id,'revision':revision,'device':torch.cuda.get_device_name(0),'box_threshold':.30,'text_threshold':.25,'torch':torch.__version__,'cases':out},indent=2)+'\n')
