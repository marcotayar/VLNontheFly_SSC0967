#!/usr/bin/env python3
"""Figures for the waypoint metric, in two versions each:

- <name>-clean.png/svg: slide version, no text at all (numeric ticks only). Marker shape = reduction technique
  (circle FP16, triangle INT8, diamond INT4, square prune 20%, X prune 50%); colour = model (dark blue 4B,
  light blue 2B). Grey solid line = oracle cell, grey dashed = random cell. Explain the key on the slide.
- <name>.png/svg: labelled reference version.

Figures: waypoint-sr1m (SR@1 m per configuration with 95% CI), waypoint-pareto (SR@1 m x median latency),
waypoint-pareto-vram (SR@1 m x peak VRAM). Filled markers = Pareto front (non-dominated on the two axes).
Arial (from ~/.config/Ultralytics/Arial.ttf when not installed), blue palette.
Reads data/waypoint-eval/waypoint-metrics.json written by eval/waypoint_metrics.py.
"""
import json, sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.text import Text

out = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/waypoint-eval')
rows = json.loads((out / 'waypoint-metrics.json').read_text())
arial = Path.home() / '.config/Ultralytics/Arial.ttf'
if arial.is_file():
    font_manager.fontManager.addfont(str(arial))
font = 'Arial' if any(f.name == 'Arial' for f in font_manager.fontManager.ttflist) else 'DejaVu Sans'
if font != 'Arial':
    print('Arial not found, using', font, file=sys.stderr)
plt.rcParams.update({'font.family': font, 'font.size': 13, 'svg.fonttype': 'none',
                     'axes.spines.top': False, 'axes.spines.right': False})
DARK, LIGHT, PALE, GREY, INK = '#0b3d91', '#5b9bd5', '#c6dbf2', '#8a94a6', '#1c2433'
SHAPE = {'fp16': 'o', 'int8': '^', 'int4': 'D', 'prune20': 's', 'prune50': 'X'}

base = {r['config']: r for r in rows if 'key' not in r}
models = [r for r in rows if 'key' in r]
style = lambda r: (DARK if r['key'].startswith('4b') else LIGHT, SHAPE[r['key'].split('-')[1]])


def save(fig, stem):
    fig.tight_layout()
    for ext in ('png', 'svg'):
        fig.savefig(out / f'{stem}.{ext}', dpi=200)
    plt.close(fig)


def references(ax, labelled):
    for name, ls in (('Oracle cell', '-'), ('Random cell', '--')):
        if name in base:
            ax.axhline(100 * base[name]['sr_1m'], color=GREY, ls=ls, lw=1.3, zorder=1,
                       label=name if labelled else None)


def bars(labelled):
    fig, ax = plt.subplots(figsize=(10, 4.8))
    x = range(len(models))
    sr = [100 * r['sr_1m'] for r in models]
    err = [[100 * (r['sr_1m'] - r['sr_1m_ci95'][0]) for r in models],
           [100 * (r['sr_1m_ci95'][1] - r['sr_1m']) for r in models]]
    ax.bar(x, sr, color=[style(r)[0] for r in models], width=0.62, zorder=2)
    ax.errorbar(x, sr, yerr=err, fmt='none', ecolor=INK, capsize=4, lw=1, zorder=3)
    references(ax, labelled)
    ax.set_ylim(0, 100)
    if labelled:
        ax.set_xticks(list(x), [r['config'] for r in models], rotation=25, ha='right')
        ax.set_ylabel('Waypoint success within 1 m (%)')
        ax.legend(loc='upper right', frameon=False, fontsize=11, ncol=2, bbox_to_anchor=(1, 1.12))
    else:
        ax.set_xticks([])
    save(fig, 'waypoint-sr1m' + ('' if labelled else '-clean'))


CANDIDATES = [(dx, dy, 'left' if dx > 0 else 'right', 'center' if dy == 0 else 'bottom' if dy > 0 else 'top')
              for dx, dy in ((16, 0), (-16, 0), (18, 18), (18, -18), (-18, 18), (-18, -18), (30, 34), (30, -34),
                             (-30, 34), (-30, -34), (50, 0), (-50, 0), (40, 52), (40, -52), (-40, 52), (-40, -52))]


def pareto(axis, xlabel, stem, labelled):
    fig, ax = plt.subplots(figsize=(7.5, 5))
    pts = sorted(models, key=lambda r: (r[axis], -r['sr_1m']))
    front, top = [], -1
    for r in pts:
        if r['sr_1m'] > top:
            front.append(r)
            top = r['sr_1m']
    ax.plot([r[axis] for r in front], [100 * r['sr_1m'] for r in front], color=PALE, lw=2.5, zorder=2)
    references(ax, labelled)
    for r in pts:
        colour, marker = style(r)
        ax.scatter(r[axis], 100 * r['sr_1m'], s=150, marker=marker, color=colour if r in front else 'white',
                   edgecolor=colour, lw=2, zorder=3)
    ax.set_ylim(-4, 100)
    if labelled:
        # Try positions around each marker; keep the first whose box avoids markers, lines and earlier labels.
        fig.canvas.draw()
        lines = [ax.transData.transform((0, 100 * base[n]['sr_1m']))[1] for n in ('Oracle cell', 'Random cell') if n in base]
        marks = [ax.transData.transform((r[axis], 100 * r['sr_1m'])) for r in pts]
        boxes = []
        for r, (mx, my) in zip(pts, marks):
            for dx, dy, ha, va in CANDIDATES:
                t = ax.annotate(r['config'], (r[axis], 100 * r['sr_1m']), xytext=(dx, dy), textcoords='offset points',
                                ha=ha, va=va, fontsize=11, color=INK,
                                arrowprops=dict(arrowstyle='-', color=GREY, lw=0.7, shrinkA=1, shrinkB=7))
                t.update_positions(fig.canvas.get_renderer())  # place the text before measuring it
                b = Text.get_window_extent(t, fig.canvas.get_renderer()).expanded(1.05, 1.2)  # text only, not the leader
                clash = (any(b.overlaps(o) for o in boxes) or any(b.y0 - 3 < y < b.y1 + 3 for y in lines) or
                         any(b.x0 - 9 < x < b.x1 + 9 and b.y0 - 9 < y < b.y1 + 9 for x, y in marks) or b.contains(mx, my) or
                         not ax.bbox.contains(b.x0, b.y0) or not ax.bbox.contains(b.x1, b.y1))
                if not clash:
                    boxes.append(b)
                    break
                t.remove()
            else:
                boxes.append(ax.annotate(r['config'], (r[axis], 100 * r['sr_1m']), xytext=(12, 0), textcoords='offset points',
                                         va='center', fontsize=11, color=INK).get_window_extent(fig.canvas.get_renderer()))
    if labelled:
        ax.set_xlabel(xlabel)
        ax.set_ylabel('Waypoint success within 1 m (%)')
        ax.legend(loc='lower right', frameon=False, fontsize=11, ncol=2, bbox_to_anchor=(1, 1.0))
    save(fig, stem + ('' if labelled else '-clean'))


for labelled in (False, True):
    bars(labelled)
    pareto('median_latency_s', 'Median inference time per request (s, RTX A2000)', 'waypoint-pareto', labelled)
    pareto('peak_vram_gib', 'Peak GPU memory (GiB)', 'waypoint-pareto-vram', labelled)
print('font', font, '| wrote', *sorted(p.name for p in out.glob('waypoint-*.png')))
