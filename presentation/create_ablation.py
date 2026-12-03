#!/usr/bin/env python3
"""Create pilot mask-coverage evaluation and a text-minimal blue Pareto figure."""
import csv,io,json,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
root=Path(__file__).resolve().parents[1]; manifest=root/'data/combined/pilot/manifest.jsonl'; cases={r['id']:r for r in map(json.loads,manifest.read_text().splitlines()) if r.get('dataset')=='tartanair'}
R=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
variants=[('2b-fp16','2B FP16 (baseline)','o'),('2b-int8','2B INT8','s'),('2b-int4','2B INT4 NF4','^'),('2b-prune20','2B magnitude pruning 20%','D'),('2b-prune50','2B magnitude pruning 50%','P'),('4b-fp16','4B FP16 (baseline)','v'),('4b-int8','4B INT8','X'),('4b-int4','4B INT4 NF4','h')]
out=root/'data/presentation';out.mkdir(parents=True,exist_ok=True);summary=[];per_frame=[]
for key,label,marker in variants:
 path=root/'ablation/results/study-gate-freshness'/f'{key}.jsonl';rows=[x for x in map(json.loads,path.read_text().splitlines()) if x.get('type')=='prediction' and x['id'] in cases];assert len(rows)==8 and len({x['id'] for x in rows})==8
 vals=[];valid=0
 for pred in rows:
  row=cases[pred['id']]; pathmask=root/'data/tartanair/raw'/row['environment']/'Data_easy/seg_lcam_front.zip'
  with zipfile.ZipFile(pathmask) as z:mask=np.asarray(Image.open(io.BytesIO(z.read(row['mask_path']))))==row['semantic_class_id']
  assert mask.sum()>0; answer=pred.get('answer');accepted=bool(pred.get('parser_accepted'));value=0.0
  if accepted and answer and answer['region'] in R:
   rr,cc=divmod(R.index(answer['region']),3);value=float(mask[rr*640//3:(rr+1)*640//3,cc*640//3:(cc+1)*640//3].sum()/mask.sum());valid+=1
  vals.append(value);per_frame.append({'variant':key,'id':row['id'],'target':row['target'],'parser_accepted':accepted,'region':answer['region'] if answer else None,'coverage':value,'latency_s':pred.get('total_seconds')})
 ok=[p['total_seconds'] for p in rows if p.get('total_seconds') is not None]; assert len(ok)==8
 summary.append({'variant':key,'model_and_technique':label,'marker':marker,'n':len(rows),'mean_target_coverage_pct':100*float(np.mean(vals)),'median_latency_s':float(np.median(ok)),'peak_allocated_vram_gib':max(p['peak_gpu_allocated_bytes'] for p in rows)/1024**3,'gate_accepted':valid,'age_le_3s':sum(bool(p.get('passes_age_lower_bound')) for p in rows)})
for x in summary:x['pareto']=not any((y['median_latency_s']<=x['median_latency_s'] and y['mean_target_coverage_pct']>=x['mean_target_coverage_pct']) and (y['median_latency_s']<x['median_latency_s'] or y['mean_target_coverage_pct']>x['mean_target_coverage_pct']) for y in summary if x is not y)
with (out/'ablation-table.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
(out/'ablation-per-frame.json').write_text(json.dumps(per_frame,indent=2)+'\n')
lines=['# Pilot ablation table','','Paired TartanAir samples only, n=8 per variant. Proxy = mean fraction of target-class mask inside the selected grid cell; invalid/low-confidence responses score 0. Higher is better. See METHODS.md for caveats.','','| Marker | Model and reduction | Median latency (s) | Peak PyTorch VRAM (GiB) | Mask coverage (%) | Valid / 8 | Pareto |','|---|---|---:|---:|---:|---:|---|']
glyph={'o':'○','s':'□','^':'△','D':'◆','P':'✚','v':'▽','X':'✕','h':'⬢'}
for x in summary:lines.append(f"| {glyph[x['marker']]} | {x['model_and_technique']} | {x['median_latency_s']:.2f} | {x['peak_allocated_vram_gib']:.2f} | {x['mean_target_coverage_pct']:.1f} | {x['gate_accepted']}/8 | {'yes' if x['pareto'] else 'no'} |")
(out/'ablation-table.md').write_text('\n'.join(lines)+'\n')
arial=Path('/home/hipolito/.config/Ultralytics/Arial.ttf')
if arial.is_file():font_manager.fontManager.addfont(str(arial))
fonts={f.name for f in font_manager.fontManager.ttflist}; font='Arial' if 'Arial' in fonts else 'Arimo' if 'Arimo' in fonts else 'DejaVu Sans';plt.rcParams.update({'font.family':font,'font.size':11,'svg.fonttype':'none'})
fig,ax=plt.subplots(figsize=(7.5,5.3),layout='constrained');ax.set_facecolor('#f7fbff');fig.patch.set_facecolor('white');ax.grid(color='#d6e5f4',linewidth=.8,zorder=0)
front=sorted((x for x in summary if x['pareto']),key=lambda x:x['median_latency_s']);ax.plot([x['median_latency_s'] for x in front],[x['mean_target_coverage_pct'] for x in front],color='#1f5f9f',lw=2,zorder=2)
for x in summary:ax.scatter(x['median_latency_s'],x['mean_target_coverage_pct'],marker=x['marker'],s=85,facecolor='#176bb2' if x['pareto'] else 'white',edgecolor='#174b7a',linewidths=1.8,zorder=3)
ax.set_xlim(10.2,16.1);ax.set_ylim(-2,35);ax.spines[['top','right']].set_visible(False);ax.spines[['left','bottom']].set_color('#466b89');ax.tick_params(colors='#214765');ax.set_xlabel('');ax.set_ylabel('')
for ext in ('png','svg'):fig.savefig(out/f'pareto-coverage-latency.{ext}',dpi=220,bbox_inches='tight',facecolor='white')
plt.close(fig);print('Font:',font);print('\n'.join(lines));print('front:',', '.join(x['variant'] for x in front))
