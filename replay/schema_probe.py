#!/usr/bin/env python3
"""Compare repository-style sampling and a stricter prompt on identical seat frames."""
import json,sys,time
from pathlib import Path
import torch,transformers
from transformers import AutoModelForImageTextToText,AutoProcessor,BitsAndBytesConfig
ROOT=Path('/workspace');sys.path.insert(0,str(ROOT/'mira_vln/scripts'));from projection import parse_region_response,decision
sys.path.insert(0,str(ROOT/'ablation'));from run import SYSTEM
rows=[json.loads(x) for x in (ROOT/'data/replay/pilot/seat-manifest.jsonl').read_text().splitlines()]
revision='15852e8c16360a2fea060d615a32b45270f8a8fc';name='Qwen/Qwen3.5-2B'
processor=AutoProcessor.from_pretrained(name,revision=revision);model=AutoModelForImageTextToText.from_pretrained(name,revision=revision,torch_dtype=torch.float16,device_map={'':0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_compute_dtype=torch.float16)).eval()
extra=' Both keys region and confidence are REQUIRED for every answer, including NONE. Output one single JSON object on one line with no Markdown or explanation. The confidence must be a JSON number between 0.0 and 1.0. Never omit confidence.'
variants=[('constrained_repo_prompt_sample_seed42',SYSTEM,42)]
regions=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
trie={}
for region in regions:
 for j in range(11):
  output=json.dumps({'region':region,'confidence':j/10},separators=(',',':'))
  node=trie
  for token in processor.tokenizer.encode(output,add_special_tokens=False): node=node.setdefault(token,{})
  node[processor.tokenizer.eos_token_id]={}
node=trie
for token in processor.tokenizer.encode('{"region":"NONE","confidence":0.0}',add_special_tokens=False): node=node.setdefault(token,{})
node[processor.tokenizer.eos_token_id]={}
out=ROOT/'ablation/results/seat-schema-probe.jsonl'
with out.open('x') as f:
 meta={'type':'metadata','model':name,'revision':revision,'precision':'bitsandbytes NF4','gpu':torch.cuda.get_device_name(0),'transformers':transformers.__version__,'sampling':{'temperature':0.5,'top_p':0.9,'top_k':40,'max_new_tokens':48},'note':'Constrained trie: confidence 0.0 to 1.0 in steps of 0.1; NONE forced to 0.0. Format is not calibration. Desktop Transformers, not TensorRT.'}
 f.write(json.dumps(meta)+'\n');f.flush()
 for variant,prompt,seed in variants:
  for index,row in enumerate(rows):
   torch.manual_seed(seed+index);torch.cuda.manual_seed_all(seed+index)
   messages=[{'role':'system','content':[{'type':'text','text':prompt}]},{'role':'user','content':[{'type':'image','url':str(ROOT/'data/replay/pilot'/row['image'])},{'type':'text','text':'Which region contains the '+row['target']+'? Return JSON only.'}]}]
   torch.cuda.synchronize();t=time.perf_counter();inputs=processor.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt',enable_thinking=False).to('cuda:0')
   prompt_len=inputs['input_ids'].shape[-1]
   def allowed(batch_id,ids):
    node=trie
    for tok in ids[prompt_len:].tolist():
     if tok not in node: return [processor.tokenizer.eos_token_id]
     node=node[tok]
    return list(node) if node else [processor.tokenizer.eos_token_id]
   with torch.inference_mode():generated=model.generate(**inputs,max_new_tokens=48,do_sample=True,temperature=.5,top_p=.9,top_k=40,prefix_allowed_tokens_fn=allowed)
   torch.cuda.synchronize();elapsed=time.perf_counter()-t;text=processor.decode(generated[0][inputs['input_ids'].shape[-1]:],skip_special_tokens=True);answer=parse_region_response(text);payload=json.dumps({'text':text,'prompt_mode':'region','stamp_sec':1,'stamp_nanosec':0,'frame_id':'offline','image_width':640,'image_height':640});accepted=decision(payload,.5) is not None
   result={'type':'prediction','variant':variant,'id':row['id'],'seed':seed+index,'text':text,'answer':answer,'accepted':accepted,'total_seconds':elapsed,'under_3s':elapsed<=3};f.write(json.dumps(result)+'\n');f.flush();print(json.dumps(result),flush=True)
