#!/usr/bin/env python3
"""Summarize the runner's JSONL, retaining invalid outputs in accuracy."""
import argparse
import json
import math
import statistics
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('results', nargs='+')
a = p.parse_args()
for name in a.results:
    rows = [json.loads(line) for line in Path(name).read_text().splitlines() if line.strip()]
    meta = next((x for x in rows if x.get('type') == 'metadata'), {})
    predictions = [x for x in rows if x.get('type') == 'prediction']
    times = sorted(x['total_seconds'] for x in predictions if 'total_seconds' in x)
    labeled = [x for x in predictions if 'expected_regions' in x]
    n = len(predictions)
    report = {'file': name, 'model': meta.get('model'), 'revision': meta.get('resolved_revision'),
              'precision': meta.get('precision'), 'n': n, 'errors': sum('error' in x for x in predictions),
              'invalid_answers': sum(not x.get('answer') for x in predictions),
              'labeled': len(labeled), 'correct': sum(x.get('correct', False) for x in labeled),
              'accuracy': sum(x.get('correct', False) for x in labeled)/len(labeled) if labeled else None,
              'median_seconds': statistics.median(times) if times else None,
              'p95_seconds_nearest_rank': times[math.ceil(.95*len(times))-1] if times else None,
              'max_seconds': max(times) if times else None,
              'max_gpu_allocated_bytes': max((x.get('peak_gpu_allocated_bytes', 0) for x in predictions), default=0)}
    print(json.dumps(report, ensure_ascii=False))
