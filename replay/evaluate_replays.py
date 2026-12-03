#!/usr/bin/env python3
"""Recompute pilot mask and gate/planner metrics from saved ROS records and dataset masks."""
import argparse,csv,json,statistics
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
REGIONS=('TOP-LEFT','TOP-CENTER','TOP-RIGHT','MIDDLE-LEFT','CENTER','MIDDLE-RIGHT','BOTTOM-LEFT','BOTTOM-CENTER','BOTTOM-RIGHT')
def evaluate(folder,frames,outdir):
 records=json.loads((folder/'ros-results.json').read_text()); rows=[]; events=Counter()
 for rec in records:
  data=np.load(frames/(rec['id']+'.npz')); mask=data['mask']; ans=rec.get('answer');region=ans.get('region') if ans else None; gate_valid=bool(ans and region in REGIONS and ans.get('confidence',-1)>=0.5); ratio=None
  if gate_valid and int(mask.sum()):
   r,c=divmod(REGIONS.index(region),3);ratio=float(mask[r*640//3:(r+1)*640//3,c*640//3:(c+1)*640//3].sum()/mask.sum())
  hit=None;uv=None;p=rec.get('selected_surface_world')
  if p is not None:
   opt=(np.array(p)-np.array(rec['camera_position']))@np.array(rec['camera_rotation'])
   if opt[2]>0:
    u,v=int(round(320+320*opt[0]/opt[2])),int(round(320+320*opt[1]/opt[2]))
    if 0<=u<640 and 0<=v<640:hit=bool(mask[v,u]);uv=[u,v]
  if hit!=rec.get('surface_hits_target_class'):raise ValueError(f"surface mismatch {rec['id']}: {hit} vs {rec.get('surface_hits_target_class')}")
  stored=rec.get('target_mask_fraction_in_cell')
  if ratio is not None and (stored is None or abs(ratio-stored)>1e-9):raise ValueError(f"mask coverage mismatch {rec['id']}")
  for kind,value in rec['events']:events[f'{kind}:{value}']+=1
  rows.append({'id':rec['id'],'frame':rec['frame'],'region':region,'gate_parser_accepted':gate_valid,'confidence':ans.get('confidence') if ans else None,'target_mask_fraction_in_cell':ratio,'selected_surface_pixel':uv,'surface_on_class':hit,'goal_count':len(rec['goals']),'planner_commands':len(rec['commands']),'inference_seconds':rec['inference_seconds'],'actual_under_3s':rec['freshness_real']})
 scored=[x for x in rows if x['target_mask_fraction_in_cell'] is not None]; pts=[x for x in rows if x['surface_on_class'] is not None]; lat=[x['inference_seconds'] for x in rows]
 summary={'sequence':folder.name,'frames':len(rows),'valid_responses':sum(x['gate_parser_accepted'] for x in rows),'coverage_scored_frames':len(scored),'mean_target_class_fraction_in_cell':statistics.mean(x['target_mask_fraction_in_cell'] for x in scored) if scored else None,'surface_scored_frames':len(pts),'surface_on_class_count':sum(x['surface_on_class'] is True for x in pts),'ros_goals':sum(x['goal_count'] for x in rows),'planner_commands':sum(x['planner_commands'] for x in rows),'event_counts':dict(events),'elapsed_seconds_median':statistics.median(lat) if lat else None,'actual_under_3s_count':sum(x['actual_under_3s'] for x in rows),'warning':'offline, retimestamped answers, simulated depth cloud, no actual flight; class-level masks; no official navigation metrics'}
 outdir.mkdir(parents=True,exist_ok=True);(outdir/(folder.name+'.json')).write_text(json.dumps({'summary':summary,'frames':rows},indent=2)+'\n')
 with (outdir/(folder.name+'.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 return summary
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--results-dir',type=Path,default=ROOT/'data/replay/results');p.add_argument('--output-dir',type=Path,default=ROOT/'data/replay/results/evaluation');a=p.parse_args()
 datasets=[('ArchVizTinyHouseDay',ROOT/'data/replay/pilot/frames'),('AmericanDiner',ROOT/'data/replay/pilot/frames'),('AmericanDiner-4b-sampled',ROOT/'data/replay/pilot/frames'),('AmericanDiner-seat10',ROOT/'data/replay/pilot/frames-seat10')]
 results=[evaluate(a.results_dir/name,frames,a.output_dir) for name,frames in datasets];print(json.dumps(results,indent=2))
