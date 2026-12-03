"""Inspect a partial multi-frame living-room reconstruction; no planner or flight."""
from pathlib import Path
import json
import mujoco
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/mujoco/living-reconstruction';P=str(OUT);FRAMES=[20,25,30,35,40]
assets=''.join(f'<mesh name="m{i}" file="mesh-{i:03d}.obj"/><texture name="t{i}" type="2d" file="texture-{i:03d}.png"/><material name="a{i}" texture="t{i}" emission="0.8" specular="0" shininess="0"/>' for i in FRAMES)
scene=''.join(f'<geom name="house{i}" type="mesh" mesh="m{i}" material="a{i}" contype="0" conaffinity="0"/>' for i in FRAMES)
XML=f'''<mujoco><compiler meshdir="{P}" texturedir="{P}"/><visual><global offwidth="640" offheight="640"/></visual><asset>{assets}</asset><worldbody><light pos="0 0 3" dir="0 1 -0.5" ambient=".7 .7 .7" diffuse=".4 .4 .4"/>{scene}<camera name="front" pos="0 0 1.2" xyaxes="1 0 0 0 0 1" fovy="90"/></worldbody></mujoco>'''
def main():
 m=mujoco.MjModel.from_xml_string(XML);d=mujoco.MjData(m);mujoco.mj_forward(m,d);r=mujoco.Renderer(m,height=640,width=640)
 try:
  r.update_scene(d,camera='front');rgb=r.render();r.enable_depth_rendering();r.update_scene(d,camera='front');depth=r.render();Image.fromarray(rgb).save(OUT/'living-smoke.png');np.save(OUT/'living-depth.npy',depth);print(json.dumps({'rgb':list(rgb.shape),'finite':int(np.isfinite(depth).sum()),'min_depth':float(depth.min())}))
 finally:r.close()
if __name__=='__main__':main()
