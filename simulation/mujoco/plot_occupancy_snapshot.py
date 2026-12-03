#!/usr/bin/env python3
"""Plot a genuine GridMap diagnostic CSV slice from a recorded simulation run."""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
font_path=Path.home()/'.config/Ultralytics/Arial.ttf'
if font_path.exists(): font_manager.fontManager.addfont(str(font_path))
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import numpy as np

root = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/mujoco/living-map-snapshot')
lines = (root/'occupancy.csv').read_text().splitlines()
meta = dict(line[2:].split(',',1) for line in lines if line.startswith('# '))
rows = list(csv.DictReader(line for line in lines if not line.startswith('#')))
nx = max(int(r['ix']) for r in rows)+1; ny = max(int(r['iy']) for r in rows)+1
# occupied is evidence > 0, inflated is the remaining inflated cells; the
# occupancy_reason supplied by GridMap retains inflation priority for queries.
img = np.zeros((ny,nx),dtype=np.uint8)
for r in rows:
    reason=int(r['occupancy_reason']); ev=int(r['evidence']); inflated=int(r['inflated_count'])
    c=3 if ev>0 else 2 if inflated else 0 if reason==0 else 4 if reason==3 else 1
    img[int(r['iy']),int(r['ix'])]=c
result=json.loads((root/'result.json').read_text()); start=result['trace'][0]['position'];goal=result['goals'][0];surface=result['selected_surfaces'][0]
res=float(meta['resolution_m']);lowerx=float(meta['lower_x_m']);lowery=float(meta['lower_y_m'])
def cell(p):
    ix=math.floor((p[0]-lowerx)/res);iy=math.floor((p[1]-lowery)/res)
    return next(r for r in rows if int(r['ix'])==ix and int(r['iy'])==iy)
start_cell=cell(start);goal_cell=cell(goal)
assert int(start_cell['occupancy_reason'])==0 and int(goal_cell['occupancy_reason'])==1
assert any(e.get('status')=='rejected:unknown_or_occupied' for e in result['events'])
colors=['#f8fbff','#dbe1e8','#80b9e5','#113b76','#a7a9c3']
plt.rcParams['font.family']='Arial'
fig,ax=plt.subplots(figsize=(7.0,6.2),layout='constrained')
ax.imshow(img,origin='lower',extent=[lowerx,lowerx+nx*res,lowery,lowery+ny*res],interpolation='nearest',cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(-.5,5.5,1),5))
ax.set_xlim(-2.4,1.6);ax.set_ylim(-.6,3.0);ax.set_aspect('equal');ax.set_xlabel('x (m)');ax.set_ylabel('y (m)')
ax.scatter(*start[:2],s=115,marker='^',facecolors='#0b3d91',edgecolors='white',linewidths=1.5,zorder=4)
ax.scatter(*goal[:2],s=150,marker='X',facecolors='#0b3d91',edgecolors='white',linewidths=1.5,zorder=4)
ax.scatter(*surface[:2],s=105,marker='D',facecolors='none',edgecolors='#143b74',linewidths=2,zorder=4)
handles=[Patch(facecolor=colors[0],edgecolor='#9ea7b1',label='Observed free'),Patch(facecolor=colors[1],label='Unknown'),Patch(facecolor=colors[2],label='Inflated'),Patch(facecolor=colors[3],label='Occupied'),Line2D([],[],marker='^',color='none',markerfacecolor='#0b3d91',label='Start'),Line2D([],[],marker='X',color='none',markerfacecolor='#0b3d91',label='Goal'),Line2D([],[],marker='D',color='#143b74',markerfacecolor='none',linestyle='none',label='Surface (XY projection)')]
if np.any(img==4):handles.insert(4,Patch(facecolor=colors[4],label='Stale free'))
fig.legend(handles=handles,loc='outside lower center',ncol=4,frameon=False,fontsize=9)
fig.savefig(root/'occupancy-map.png',dpi=220,facecolor='white');fig.savefig(root/'occupancy-map.svg',facecolor='white');plt.close(fig)
# Clean square for slides: legend and coordinate labels belong on the slide.
fig,ax=plt.subplots(figsize=(6,6));fig.subplots_adjust(left=0,right=1,bottom=0,top=1)
ax.imshow(img,origin='lower',extent=[lowerx,lowerx+nx*res,lowery,lowery+ny*res],interpolation='nearest',cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(-.5,5.5,1),5))
ax.set_xlim(-2.4,1.6);ax.set_ylim(-.8,3.2);ax.set_aspect('equal');ax.axis('off')
ax.scatter(*start[:2],s=160,marker='^',facecolors='#0b3d91',edgecolors='white',linewidths=1.8,zorder=4)
ax.scatter(*goal[:2],s=185,marker='X',facecolors='#0b3d91',edgecolors='white',linewidths=1.8,zorder=4)
ax.scatter(*surface[:2],s=145,marker='D',facecolors='none',edgecolors='#143b74',linewidths=2,zorder=4)
fig.savefig(root/'occupancy-map-clean.png',dpi=220,facecolor='white');fig.savefig(root/'occupancy-map-clean.svg',facecolor='white')
# The slide variant omits the surface projection, which is at another altitude.
ax.collections[-1].remove()
# Enlarge marker area for phone and classroom display in the slide only.
for marker in ax.collections:
    marker.set_sizes(marker.get_sizes() * 3)
fig.savefig(root/'occupancy-map-slide.png',dpi=220,facecolor='white');fig.savefig(root/'occupancy-map-slide.svg',facecolor='white');plt.close(fig)

summary={'provenance':'new isolated repeat of TartanAir ArchVizTinyHouseDay P003 frame 25; scripted MIDDLE-LEFT; simulated RGB-D; no VLM','slice':meta,'start_xyz_m':start,'goal_xyz_m':goal,'surface_xyz_m':surface,'start_cell':start_cell,'goal_cell':goal_cell,'planner_events':result['events'],'whole_slice_counts':dict(Counter(map(int,img.ravel()))),'display_category_mapping':{'0':'observed free','1':'unknown','2':'inflated non-occupied (may include unknown or stale)','3':'occupied evidence > 0','4':'stale free'},'plot_bounds_xy_m':{'x':[-2.4,1.6],'y':[-0.8,3.2]},'markers':{'triangle':'start','X':'goal','diamond':'surface XY projection'},'colors':colors,'note':'Recorded GridMap slice at goal callback; surface marker is XY projection from a different altitude; partial visual-only scene, not a collision safety proof.'}
(root/'occupancy-metadata.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({'start':start_cell,'goal':goal_cell,'counts':summary['whole_slice_counts']},indent=2))
