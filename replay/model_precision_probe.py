#!/usr/bin/env python3
"""Sample original repository prompt using alternative model sizes/precision."""
import json,sys,time
from pathlib import Path
import torch,transformers
from transformers import AutoModelForImageTextToText,AutoProcessor,BitsAndBytesConfig
root=Path('/workspace');sys.path.insert(0,str(root/'mira_vln/scripts'));from projection import parse_region_response,decision
sys.path.insert(0,str(root/'ablation'));from run import SYSTEM
variant=sys.argv[1]; variants={'2b-fp16':('Qwen/Qwen3.5-2B','15852e8c16360a2fea060d615a32b45270f8a8fc',False),'4b-int4':('Qwen/Qwen3.5-4B','851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a',True)}
name,revision,quant=variants[variant];manifest=Path(sys.argv[2]) if len(sys.argv)>2 else root/'data/replay/pilot/manifest.jsonl';rows=list(map(json.loads,manifest.read_text().splitlines()));processor=AutoProcessor.from_pretrained(name,revision=revision)
kwargs={'torch_dtype':torch.float16,'device_map':{'':0},'revision':revision}
if quant:kwargs['quantization_config']=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_compute_dtype=torch.float16)
model=AutoModelForImageTextToText.from_pretrained(name,**kwargs).eval();out=Path(sys.argv[3]) if len(sys.argv)>3 else root/'ablation/results'/f'replay-sample-{variant}.jsonl'
with out.open('x') as f:
 f.write(json.dumps({'type':'metadata','variant':variant,'model':name,'revision':revision,'gpu':torch.cuda.get_device_name(0),'transformers':transformers.__version__,'sampling':{'temperature':0.5,'top_p':0.9,'top_k':40,'max_new_tokens':48},'warning':'desktop, not TensorRT; single pass; no warmup; confidence uncalibrated'})+'\n');f.flush()
 for row in rows:
  seed=42+row['frame'];torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
  messages=[{'role':'system','content':[{'type':'text','text':SYSTEM}]},{'role':'user','content':[{'type':'image','url':str(root/'data/replay/pilot'/row['image'])},{'type':'text','text':'Which region contains the '+row['target']+'? Return JSON only.'}]}]
  torch.cuda.synchronize();t=time.perf_counter();inputs=processor.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt',enable_thinking=False).to('cuda:0')
  try:
   with torch.inference_mode(): generated=model.generate(**inputs,max_new_tokens=48,do_sample=True,temperature=.5,top_p=.9,top_k=40)
   torch.cuda.synchronize();elapsed=time.perf_counter()-t;text=processor.decode(generated[0][inputs['input_ids'].shape[-1]:],skip_special_tokens=True);answer=parse_region_response(text);payload=json.dumps({'text':text,'prompt_mode':'region','stamp_sec':1,'stamp_nanosec':0,'frame_id':'offline','image_width':640,'image_height':640});accepted=decision(payload,.5) is not None
   result={'type':'prediction','id':row['id'],'seed':seed,'text':text,'answer':answer,'accepted':accepted,'total_seconds':elapsed,'under_3s':elapsed<=3}
  except Exception as e:result={'type':'prediction','id':row['id'],'seed':seed,'error':str(e)}
  f.write(json.dumps(result)+'\n');f.flush();print(json.dumps(result),flush=True)
