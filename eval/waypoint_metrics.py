#!/usr/bin/env python3
"""Waypoint metric: where would the region gate send the drone, and how far is that from the object?

For each TartanAir case the chosen 3x3 cell is turned into the gate's 3D target with the
unchanged `projection.surface` (median-depth visible point, 0.25-4 m, >= 5 pixels), using the
dataset depth as the point cloud. The error is the distance from that point to the nearest
3D point of the target semantic class. A case succeeds when the error is at most the threshold;
a rejected answer, NONE, low confidence or an empty cell counts as a failure.

Baselines use the same projection: always CENTER, a uniformly random cell (expectation over
the nine cells) and the oracle cell (smallest error, the ceiling of any 3x3 grid answer).

Run from the repository root:
  python3 eval/waypoint_metrics.py --manifest data/tartanair/pilot/manifest.jsonl \
      --results ablation/results/study-waypoints --out data/waypoint-eval
"""
import argparse, io, json, math, sys, zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mira_vln' / 'scripts'))
from projection import REGIONS, parse_region_response, surface  # noqa: E402

RAW = Path('data/tartanair/raw')
SIZE, F = 640, 320.0
K = np.array([F, 0, SIZE / 2, 0, F, SIZE / 2, 0, 0, 1])
# mira_vln/config/region_gate.yaml
MIN_DEPTH, MAX_DEPTH, MIN_PIXELS, MIN_CONFIDENCE = 0.25, 4.0, 5, 0.5
THRESHOLDS = (0.5, 1.0, 2.0)
# Tommaselli's ablation: Qwen 2B, Qwen 4B, pruning, light quantization, hard quantization
ORDER = ['2b-fp16', '4b-fp16', '4b-prune20', '4b-prune50', '4b-int8', '4b-int4', '2b-prune20', '2b-prune50', '2b-int8', '2b-int4']
LABELS = {'2b-fp16': '2B FP16', '2b-int8': '2B INT8', '2b-int4': '2B INT4 (NF4)',
          '2b-prune20': '2B prune 20%', '2b-prune50': '2B prune 50%', '4b-fp16': '4B FP16',
          '4b-int8': '4B INT8', '4b-int4': '4B INT4 (NF4)',
          '4b-prune20': '4B prune 20%', '4b-prune50': '4B prune 50%'}


def load_scene(case):
    env, traj = case['environment'], case['trajectory']
    frame = int(Path(case['mask_path']).name[:6])
    base, folder = f'{env}/Data_easy/{traj}', RAW / env / 'Data_easy'
    with zipfile.ZipFile(folder / 'depth_lcam_front.zip') as dz:
        raw = dz.read(f'{base}/depth_lcam_front/{frame:06d}_lcam_front_depth.png')
    with zipfile.ZipFile(folder / 'seg_lcam_front.zip') as sz:
        seg = np.array(Image.open(io.BytesIO(sz.read(f'{base}/seg_lcam_front/{frame:06d}_lcam_front_seg.png'))))
    depth = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED).view('<f4').squeeze()
    v, u = np.indices(depth.shape)
    points = np.stack(((u - K[2]) * depth / F, (v - K[5]) * depth / F, depth), -1)
    target = points[(seg == case['semantic_class_id']) & np.isfinite(depth) & (depth > 0)]
    return points.reshape(-1, 3), target


def cell_errors(points, target):
    """Gate target and its distance to the nearest object point, for each of the nine cells."""
    out = []
    for cell in range(9):
        goal = surface(points, np.zeros(3), np.eye(3), K, SIZE, SIZE, cell, MIN_DEPTH, MAX_DEPTH, MIN_PIXELS)
        if goal is None or not len(target):
            out.append((None, math.inf))
        else:
            out.append((goal.tolist(), float(np.sqrt(((target - goal) ** 2).sum(1).min()))))
    return out


def gate_cell(row):
    """Cell index the unchanged gate would accept from this answer, or None."""
    choice = parse_region_response(row.get('text'))
    if choice and choice['region'] in REGIONS and MIN_CONFIDENCE <= choice['confidence'] <= 1:
        return REGIONS.index(choice['region'])
    return None


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def summarize(name, errors, latency=None, memory=None, valid=None, grid=None):
    errors = np.asarray(errors, float)
    n = errors.size if errors.ndim == 1 else errors.shape[0]
    row = {'config': name, 'cases': int(n)}
    for t in THRESHOLDS:
        hits = (errors <= t).mean(-1) if errors.ndim == 2 else (errors <= t)
        k = float(hits.sum())
        row[f'sr_{t:g}m'] = k / n
        row[f'sr_{t:g}m_ci95'] = wilson(k, n)
    row['median_error_m'] = float(np.median(errors))
    finite = errors[np.isfinite(errors)]
    row['mean_error_valid_m'] = float(finite.mean()) if finite.size else None
    if valid is not None:
        row['valid_waypoints'] = int(valid)
    if grid is not None:
        row['grid_accuracy'] = grid / n
    if latency is not None:
        row['median_latency_s'] = float(np.median(latency))
        row['p90_latency_s'] = float(np.percentile(latency, 90))
    if memory is not None:
        row['peak_vram_gib'] = float(max(memory)) / 2**30
    return row


def path_in_cell(rows, per_case, ids, out):
    """Felipe's metric (eval/path_in_cell.py): chosen cell contains the projected T+1..T+10 camera path."""
    path = out / 'path-in-cell.json'
    if not path.exists():
        return
    counts = json.loads(path.read_text())
    seen = [i for i in ids if sum(counts[i]['cell_counts'])]
    touched = lambda i, c: c is not None and counts[i]['cell_counts'][c] > 0
    for r in rows:
        if r['config'] == 'Oracle cell':
            hits = len(seen)
        elif r['config'] == 'Always CENTER':
            hits = sum(touched(i, 4) for i in seen)
        elif r['config'] == 'Random cell':
            hits = sum(sum(n > 0 for n in counts[i]['cell_counts']) / 9 for i in seen)
        else:
            hits = sum(touched(i, per_case[i][r['key']]['cell']) for i in seen)
        r['path_in_cell'] = hits / len(seen)
        r['path_in_cell_ci95'] = wilson(hits, len(seen))
        r['path_cases'] = len(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='data/tartanair/pilot/manifest.jsonl')
    ap.add_argument('--results', default='ablation/results/study-waypoints')
    ap.add_argument('--out', default='data/waypoint-eval')
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cases = [json.loads(line) for line in Path(args.manifest).read_text().splitlines() if line.strip()]
    cache = out / 'cell-errors.json'
    table = json.loads(cache.read_text()) if cache.exists() else {}
    for i, case in enumerate(cases):
        if case['id'] not in table:
            table[case['id']] = cell_errors(*load_scene(case))
            print(f'[{i + 1}/{len(cases)}] {case["id"]}', file=sys.stderr)
    cache.write_text(json.dumps(table))

    ids = [c['id'] for c in cases]
    err = np.array([[e for _, e in table[i]] for i in ids])  # cases x 9
    rows = [summarize('Oracle cell', err.min(1)), summarize('Always CENTER', err[:, 4]),
            summarize('Random cell', err)]
    per_case = {i: {'oracle_cell': int(np.argmin(err[k])), 'cells_m': err[k].tolist()} for k, i in enumerate(ids)}

    for name in ORDER:
        path = Path(args.results) / f'{name}.jsonl'
        if not path.exists():
            continue
        preds = {r['id']: r for r in map(json.loads, path.read_text().splitlines()) if r.get('type') == 'prediction'}
        if set(ids) - set(preds):
            print(f'skip {name}: {len(preds)}/{len(ids)} cases done', file=sys.stderr)
            continue
        chosen, lat, mem, valid, grid = [], [], [], 0, 0
        for k, i in enumerate(ids):
            r, cell = preds[i], gate_cell(preds[i])
            e = err[k, cell] if cell is not None else math.inf
            valid += math.isfinite(e)
            grid += cell is not None and REGIONS[cell] in r['expected_regions']
            chosen.append(e)
            lat.append(r['total_seconds'])
            mem.append(r['peak_gpu_allocated_bytes'])
            per_case[i][name] = {'cell': cell, 'error_m': e}
        # Prefer the controlled latency re-run (same 12 cases, back to back on one GPU) when it is complete.
        timed = Path(args.results) / 'latency' / f'{name}.jsonl'
        source = '67-case run'
        if timed.exists():
            t = [r['total_seconds'] for r in map(json.loads, timed.read_text().splitlines()) if r.get('type') == 'prediction']
            if len(t) >= 12:
                lat, source = t, 'controlled re-run'
        rows.append(summarize(LABELS[name], chosen, lat, mem, valid, grid) | {'key': name, 'latency_source': source})

    path_in_cell(rows, per_case, ids, out)
    (out / 'waypoint-metrics.json').write_text(json.dumps(rows, indent=1))
    (out / 'waypoint-per-case.json').write_text(json.dumps(per_case, indent=1, default=str))
    head = '| Config | SR@1 m [95% CI] | SR@0.5 m | SR@2 m | Median error (m) | Grid acc. | Valid | Median latency (s) | Peak VRAM (GiB) |'
    lines = [head, '|' + '---|' * 9]
    fmt = lambda x, f='{:.2f}': '—' if x is None else f.format(x)
    for r in rows:
        lo, hi = r['sr_1m_ci95']
        lines.append(f"| {r['config']} | {100 * r['sr_1m']:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}] | "
                     f"{100 * r['sr_0.5m']:.0f}% | {100 * r['sr_2m']:.0f}% | {fmt(r['median_error_m'])} | "
                     f"{fmt(r.get('grid_accuracy'), '{:.0%}')} | {r.get('valid_waypoints', '—')} | "
                     f"{fmt(r.get('median_latency_s'), '{:.1f}')} | {fmt(r.get('peak_vram_gib'))} |")
    (out / 'waypoint-table.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    technique_table(rows, out)


TECHNIQUE = {'fp16': 'None (FP16 baseline)', 'int8': 'Light quantization: INT8 (bitsandbytes)',
             'int4': 'Hard quantization: INT4 NF4 (bitsandbytes)', 'prune20': 'Pruning: 20% magnitude',
             'prune50': 'Pruning: 50% magnitude'}


def path_cell(r):
    if 'path_in_cell' not in r:
        return '—'
    lo, hi = r['path_in_cell_ci95']
    return f"{100 * r['path_in_cell']:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}] (n={r['path_cases']})"


def technique_table(rows, out):
    """Reduction technique -> computational cost -> waypoint metric, deltas against the same model in FP16."""
    models = {r['key']: r for r in rows if 'key' in r}
    head = ['Model', 'Reduction technique', 'Median latency (s)', 'Δ latency', 'Peak VRAM (GiB)', 'Δ VRAM',
            'SR@1 m [95% CI]', 'Δ SR@1 m (pp)', 'Median error (m)', 'Valid waypoints', 'Path in cell (Felipe)']
    md, csv = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)], [','.join(head)]
    for key in ORDER:
        if key not in models:
            continue
        r, size, tech = models[key], *key.split('-')
        ref = models.get(f'{size}-fp16')
        dl = f"{100 * (r['median_latency_s'] / ref['median_latency_s'] - 1):+.0f}%" if ref else ''
        dv = f"{100 * (r['peak_vram_gib'] / ref['peak_vram_gib'] - 1):+.0f}%" if ref else ''
        ds = f"{100 * (r['sr_1m'] - ref['sr_1m']):+.0f}" if ref else ''
        lo, hi = r['sr_1m_ci95']
        cells = [size.upper(), TECHNIQUE[tech], f"{r['median_latency_s']:.1f}", dl, f"{r['peak_vram_gib']:.2f}", dv,
                 f"{100 * r['sr_1m']:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}]", ds, f"{r['median_error_m']:.2f}",
                 f"{r['valid_waypoints']}/{r['cases']}", path_cell(r)]
        md.append('| ' + ' | '.join(cells) + ' |')
        csv.append(','.join(f'"{c}"' for c in cells))
    for name in ('Oracle cell', 'Always CENTER', 'Random cell'):
        r = next(x for x in rows if x['config'] == name)
        lo, hi = r['sr_1m_ci95']
        md.append(f"| — | {name} (reference) | — | | — | | {100 * r['sr_1m']:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}] | | "
                  f"{r['median_error_m']:.2f} | | {path_cell(r)} |")
    (out / 'technique-table.md').write_text('\n'.join(md) + '\n')
    (out / 'technique-table.csv').write_text('\n'.join(csv) + '\n')


if __name__ == '__main__':
    main()
