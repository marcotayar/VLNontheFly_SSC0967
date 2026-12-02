#!/usr/bin/env python3
"""Offline SAM mask vs original whole-cell surface selection on paired samples."""
import io,json,sys,zipfile
from pathlib import Path
from types import SimpleNamespace
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'mira_vln/scripts'))
from projection import REGIONS,rotation,surface,approach
rows=[json.loads(x) for x in (ROOT/'data/combined/pilot/manifest.jsonl').read_text().splitlines() if 'tartanair-' in x]
preds={x['id']:x for x in map(json.loads,(ROOT/'ablation/results/study-gate-freshness/4b-fp16.jsonl').read_text().splitlines()) if x['type']=='prediction'}
detections={x['id']:x for x in json.loads((ROOT/'review/detector-predictions.json').read_text())['cases']}
segmentations={x['id']:x for x in json.loads((ROOT/'review/segmentation-predictions.json').read_text())['cases']}
A=np.array([[0,0,1],[1,0,0],[0,1,0]]); E=np.array([[0,1,0],[1,0,0],[0,0,-1]]); k=[320,0,320,0,320,320,0,0,1]
fig,axes=plt.subplots(4,2,figsize=(14,23),constrained_layout=True); results=[]; tiles=[]
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
for ax,row in zip(axes.flat,rows):
 env,traj=row['environment'],row['trajectory']; t=int(Path(row['mask_path']).name[:6]); base=f'{env}/Data_easy/{traj}'; folder=ROOT/'data/tartanair/raw'/env/'Data_easy'
 with zipfile.ZipFile(folder/'image_lcam_front.zip') as iz,zipfile.ZipFile(folder/'depth_lcam_front.zip') as dz,zipfile.ZipFile(folder/'seg_lcam_front.zip') as sz:
  poses=np.loadtxt(io.BytesIO(iz.read(base+'/pose_lcam_front.txt')))
  raw=cv2.imdecode(np.frombuffer(dz.read(f'{base}/depth_lcam_front/{t:06d}_lcam_front_depth.png'),np.uint8),cv2.IMREAD_UNCHANGED)
  seg=np.array(Image.open(io.BytesIO(sz.read(row['mask_path']))))
 depth=raw.view('<f4').squeeze(); yy,xx=np.indices(depth.shape); valid=np.isfinite(depth)&(depth>0)&(depth<50)
 u=xx[valid];v=yy[valid];z=depth[valid]; optical=np.column_stack(((u-320)*z/320,(v-320)*z/320,z)); q=poses[t,3:7]; R=rotation(SimpleNamespace(x=q[0],y=q[1],z=q[2],w=q[3])); cam=E@R@A; points=optical@cam.T
 region=preds[row['id']]['answer']['region']; region='CENTER' if region=='MIDDLE-CENTER' else region; cell=REGIONS.index(region); rr,cc=divmod(cell,3)
 det=detections[row['id']]; cellrow,cellcol=divmod(cell,3); eligible=[]
 for b in det['boxes']:
  x1,y1,x2,y2=b['box_xyxy']; overlap=max(0,min(x2,(cellcol+1)*640//3)-max(x1,cellcol*640//3))*max(0,min(y2,(cellrow+1)*640//3)-max(y1,cellrow*640//3)); area=max(0,x2-x1)*max(0,y2-y1)
  if area>0 and overlap>=max(128,.10*area): eligible.append(b)
 selected=max(eligible,key=lambda b:b['score']) if eligible else None
 pixel_mask=np.zeros_like(u,dtype=bool)
 if selected is not None:
  x1,y1,x2,y2=selected['box_xyxy']; pixel_mask=(u>=x1)&(u<x2)&(v>=y1)&(v<y2)
  segpath=segmentations[row['id']]['mask_file']
  if segpath is None: raise ValueError('Selected box lacks segmentation')
  sam_mask=np.array(Image.open(ROOT/segpath))>0; pixel_mask &= sam_mask[v,u]
 in_cell=(u>=cc*640//3)&(u<(cc+1)*640//3)&(v>=rr*640//3)&(v<(rr+1)*640//3); usable=pixel_mask&in_cell&(z>=.25)&(z<=4.)
 origin=np.zeros(3); original=surface(points,origin,cam,k,640,640,cell,.25,4.,5)
 mask_total=int(pixel_mask.sum()); overlap=int((pixel_mask&in_cell).sum()); sufficient=selected is not None
 masked=surface(points[pixel_mask],origin,cam,k,640,640,cell,.25,4.,5) if sufficient else None
 def pixel(point):
  if point is None:return None
  opt=point@cam; return [int(round(320+320*opt[0]/opt[2])),int(round(320+320*opt[1]/opt[2]))]
 def info(point):
  if point is None:return {'point':None,'pixel':None,'on_mask':False,'goal':None,'hold':'insufficient_segmentation_depth_support'}
  uv=pixel(point); assert 0<=uv[0]<640 and 0<=uv[1]<640
  goal=approach(origin,point,.8,1.5)
  return {'point':point.tolist(),'pixel':uv,'on_mask':bool(seg[uv[1],uv[0]]==row['semantic_class_id']),'goal':goal.tolist() if goal is not None else None,'hold':None if goal is not None else 'within_standoff'}
 baseline=info(original); masked_info=info(masked)
 if not sufficient: masked_info['hold']='no_detector_box_with_cell_overlap'
 # Ground-truth mask is used only for evaluation, never to select points.
 record_detector=selected
 record={'id':row['id'],'predicted_cell':region,'detector_box':record_detector,'detector_box_count':len(det['boxes']),'detector_seconds':det['elapsed_seconds'],'sam_pixels_in_cell':int((pixel_mask&in_cell).sum()),'sam_pixels_total':mask_total,'overlap_fraction':overlap/mask_total if mask_total else 0,'overlap_threshold_pass':sufficient,'eligible_mask_depth_pixels':int(usable.sum()),'baseline':baseline,'segmentation_result':masked_info}; results.append(record)
 ax.scatter(points[::20,0],points[::20,1],s=.25,c='lightgray'); ax.scatter(points[pixel_mask][::5,0],points[pixel_mask][::5,1],s=1,c='limegreen',label='target-class depth')
 ax.scatter([0],[0],c='black',marker='^',s=65,label='camera')
 if original is not None: ax.scatter(original[0],original[1],c='red',marker='x',s=65,label='baseline surface')
 if masked is not None: ax.scatter(masked[0],masked[1],c='blue',marker='x',s=65,label='masked surface')
 for data,color,label in ((baseline,'red','baseline candidate'),(masked_info,'blue','masked candidate')):
  if data['goal'] is not None: ax.scatter(data['goal'][0],data['goal'][1],c=color,marker='*',s=120,label=label)
 ax.set(xlim=(-5,5),ylim=(-5,5),xlabel='east (m)',ylabel='north (m)',title=f'{env} {traj} {t} {row["target"]} — {region}');ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=6,loc='upper right')
 im=Image.open(ROOT/'data/combined/pilot'/row['image']).convert('RGB'); arr=np.array(im); m=seg==row['semantic_class_id'];arr[m]=(arr[m].astype(float)*.55+np.array([0,255,80])*.45).astype('uint8');im=Image.fromarray(arr);d=ImageDraw.Draw(im)
 for i in (1,2):d.line((i*640//3,0,i*640//3,640),fill='white',width=2);d.line((0,i*640//3,640,i*640//3),fill='white',width=2)
 d.rectangle((cc*640//3,rr*640//3,(cc+1)*640//3-1,(rr+1)*640//3-1),outline='red',width=4)
 if selected is not None: d.rectangle(tuple(selected['box_xyxy']),outline='cyan',width=4)
 if selected is not None:
  sam_overlay=Image.new('RGBA',(640,640),(0,0,0,0)); sam_overlay.putalpha(Image.fromarray(sam_mask.astype('uint8')*85)); sam_overlay.paste((25,100,255,85),mask=sam_overlay.getchannel('A')); im=Image.alpha_composite(im.convert('RGBA'),sam_overlay).convert('RGB'); d=ImageDraw.Draw(im)
 for data,color in ((baseline,'yellow'),(masked_info,'blue')):
  if data['pixel']:
   x,y=data['pixel']; d.line((x-12,y,x+12,y),fill=color,width=4);d.line((x,y-12,x,y+12),fill=color,width=4)
 im=im.resize((420,420)); tile=Image.new('RGB',(440,495),'#111');tile.paste(im,(10,0));d=ImageDraw.Draw(tile)
 for i,s in enumerate((f'{env} {traj} {t}: {row["target"]}',f'eligible mask depth pixels: {int(usable.sum())}',f"segmentation: {'candidate' if masked_info['goal'] else masked_info['hold']}")):d.text((8,426+i*20),s,font=font,fill='white')
 tiles.append(tile)
fig.suptitle('Offline detector + SAM segmentation comparison; single-frame dense depth, not planner output',fontsize=14);fig.savefig(ROOT/'review/segmentation-map.png',dpi=110);plt.close(fig)
sheet=Image.new('RGB',(880,1980),'black')
for i,tile in enumerate(tiles):sheet.paste(tile,((i%2)*440,(i//2)*495))
sheet.save(ROOT/'review/segmentation-images.jpg',quality=94)
(ROOT/'review/segmentation-results.json').write_text(json.dumps(results,indent=2)+'\n')
for r in results: print(r['id'], 'usable',r['eligible_mask_depth_pixels'],'baseline mask',r['baseline']['on_mask'],'seg surface mask',r['segmentation_result']['on_mask'],'seg hold',r['segmentation_result']['hold'])
