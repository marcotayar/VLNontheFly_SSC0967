"""Check whether a single RGB-D house mesh can be rendered in MuJoCo."""
from pathlib import Path
import json
import mujoco
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/mujoco/house-reconstruction';P=str(OUT)
XML=f'''<mujoco><compiler meshdir="{P}" texturedir="{P}"/><visual><global offwidth="320" offheight="320"/></visual>
<asset><mesh name="house" file="house.obj"/><texture name="house" type="2d" file="house-texture.png"/><material name="house" texture="house" emission="0.8" specular="0" shininess="0"/></asset>
<worldbody><light pos="0 0 3" dir="0 1 -0.5" ambient=".7 .7 .7" diffuse=".4 .4 .4"/><geom name="house_visual" type="mesh" mesh="house" material="house" contype="0" conaffinity="0"/><camera name="front" pos="0 0 1.2" xyaxes="1 0 0 0 0 1" fovy="90"/></worldbody></mujoco>'''
def main():
 model=mujoco.MjModel.from_xml_string(XML);data=mujoco.MjData(model);mujoco.mj_forward(model,data);renderer=mujoco.Renderer(model,height=320,width=320)
 try:
  renderer.update_scene(data,camera='front');rgb=renderer.render();renderer.enable_depth_rendering();renderer.update_scene(data,camera='front');depth=renderer.render();Image.fromarray(rgb).save(OUT/'mujoco-house-smoke.png');np.save(OUT/'mujoco-house-depth.npy',depth)
  print(json.dumps({'rgb':list(rgb.shape),'finite_depth':int(np.isfinite(depth).sum()),'min_depth':float(depth.min()),'max_depth':float(depth.max())}))
 finally:renderer.close()
if __name__=='__main__':main()
