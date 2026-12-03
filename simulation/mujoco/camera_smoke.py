"""Offscreen MuJoCo room/camera smoke test; no ROS, control, or flight."""
import json
from pathlib import Path
import mujoco
import numpy as np
from PIL import Image

XML='''<mujoco model="vln_room_smoke">
<visual><global offwidth="640" offheight="480"/></visual>
<worldbody>
 <light pos="0 1 4" dir="0 0 -1" diffuse=".8 .8 .8"/>
 <geom name="floor" type="plane" size="4 4 .1" rgba=".48 .48 .43 1"/>
 <geom name="back" type="box" pos="0 4 1.5" size="3 .08 1.5" rgba=".75 .79 .84 1"/>
 <geom name="left" type="box" pos="-3 1 1.5" size=".08 3 1.5" rgba=".75 .79 .84 1"/>
 <geom name="right" type="box" pos="3 1 1.5" size=".08 3 1.5" rgba=".75 .79 .84 1"/>
 <geom name="table" type="box" pos="0 2.8 .4" size=".75 .45 .4" rgba=".35 .25 .17 1"/>
 <geom name="blue_target" type="box" pos="0 2.8 1.04" size=".22 .22 .24" rgba=".08 .3 .85 1"/>
 <camera name="drone_camera" pos="0 0 1.2" xyaxes="1 0 0 0 0 1" fovy="65"/>
</worldbody></mujoco>'''

def main():
    model=mujoco.MjModel.from_xml_string(XML);data=mujoco.MjData(model);mujoco.mj_forward(model,data)
    renderer=mujoco.Renderer(model,height=480,width=640)
    try:
        renderer.update_scene(data,camera='drone_camera');rgb=renderer.render()
        renderer.enable_depth_rendering();renderer.update_scene(data,camera='drone_camera');depth=renderer.render()
        out=Path('data/mujoco/camera-smoke');out.mkdir(parents=True,exist_ok=True)
        Image.fromarray(rgb).save(out/'room-rgb.png');np.save(out/'room-depth.npy',depth)
        info={'rgb_shape':list(rgb.shape),'depth_shape':list(depth.shape),'finite_depth_pixels':int(np.isfinite(depth).sum()),'depth_min_m':float(np.nanmin(depth)),'depth_max_m':float(np.nanmax(depth))}
        (out/'capture.json').write_text(json.dumps(info,indent=2)+'\n');print('MUJOCO_CAMERA_OK',json.dumps(info),flush=True)
    finally:renderer.close()

if __name__=='__main__':main()
