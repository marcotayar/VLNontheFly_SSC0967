#!/usr/bin/env python3
"""Summarize paired pilot outputs separately by dataset."""
import json, math, statistics, sys
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else 'ablation/results/study-20261201')
for file in sorted(root.glob('*.jsonl')):
 rows=[json.loads(x) for x in file.read_text().splitlines() if x.strip()]
 if not rows or rows[0].get('type')!='metadata': continue
 meta=rows[0];pred=[x for x in rows[1:] if x.get('type')=='prediction']
 for dataset in ('tartanair','aerialvg'):
  subset=[x for x in pred if x['id'].startswith(dataset+'-')]; times=sorted(x['total_seconds'] for x in subset if 'total_seconds' in x)
  print(json.dumps({'variant':file.stem,'dataset':dataset,'n':len(subset),'expected':8,
   'correct':sum(bool(x.get('correct')) for x in subset), 'parser_accepted':sum(bool(x.get('parser_accepted')) for x in subset), 'parser_and_age_lower_bound':sum(bool(x.get('parser_and_age_lower_bound')) for x in subset), 'parser_correct':sum(bool(x.get('parser_correct')) for x in subset), 'invalid':sum('answer' in x and not x['answer'] for x in subset),
   'errors':sum('error' in x for x in subset),'median_s':round(statistics.median(times),3) if times else None,
   'p95_s':round(times[math.ceil(.95*len(times))-1],3) if times else None,
   'gpu_peak_mib':round(max((x.get('peak_gpu_allocated_bytes',0) for x in subset),default=0)/2**20,1),
   'pruning':meta.get('pruning')}))
