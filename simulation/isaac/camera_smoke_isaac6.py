"""Render RGB and optical Z depth from a procedural room, with no ROS or flight."""
import faulthandler
faulthandler.dump_traceback_later(60, repeat=True)
from isaacsim import SimulationApp
import os
app = SimulationApp({'headless': os.environ.get('VLN_GUI_RENDER') != '1', 'hide_ui': True, 'width': 640, 'height': 480, 'multi_gpu': False})
try:
    print('STAGE: app started', flush=True)
    import json
    from pathlib import Path
    import numpy as np
    import omni.timeline
    import omni.usd
    from isaacsim.sensors.experimental.rtx import CameraSensor, RtxCamera
    from pxr import Gf, UsdGeom, UsdLux
    from PIL import Image

    out = Path('/workspace/data/isaac/camera-smoke'); out.mkdir(parents=True, exist_ok=True)
    print('STAGE: imports complete', flush=True)
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    def cube(name, center, scale, color):
        obj=UsdGeom.Cube.Define(stage, '/World/'+name);obj.CreateSizeAttr(1.0)
        obj.AddTranslateOp().Set(Gf.Vec3d(*center));obj.AddScaleOp().Set(Gf.Vec3f(*scale))
        obj.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    cube('Floor',(0,2,-.08),(6,6,.16),(.55,.52,.45))
    cube('BackWall',(0,5,1.5),(6,.12,3),(.78,.81,.84))
    cube('LeftWall',(-3,2,1.5),(.12,6,3),(.72,.76,.8))
    cube('RightWall',(3,2,1.5),(.12,6,3),(.72,.76,.8))
    cube('Table',(0,3,.45),(1.5,.9,.9),(.32,.22,.16))
    cube('BlueTarget',(0,3,1.0),(.45,.45,.5),(.1,.35,.8))
    dome=UsdLux.DomeLight.Define(stage,'/World/Light');dome.CreateIntensityAttr(900)
    print('STAGE: scene complete', flush=True)
    camera=RtxCamera('/World/Camera',tick_rate=10.,translations=np.array([0.,0.,1.2]),orientations=np.array([1.,1.,0.,0.])/np.sqrt(2.))
    camera.camera.set_focal_lengths(18.0);camera.camera.set_clipping_ranges(.05,100.)
    print('STAGE: camera created', flush=True)
    sensor=CameraSensor(camera,resolution=(480,640),annotators=['rgb','distance_to_image_plane'])
    print('STAGE: sensor created', flush=True)
    timeline=omni.timeline.get_timeline_interface();timeline.play()
    rgb=depth=None
    for _ in range(180):
        app.update()
        rgb,_=sensor.get_data('rgb');depth,_=sensor.get_data('distance_to_image_plane')
        if rgb is not None and depth is not None:
            r=rgb.numpy();d=depth.numpy()
            if r.size and d.size and np.isfinite(d).any(): break
    if rgb is None or depth is None: raise RuntimeError('camera did not return RGB and depth')
    r=rgb.numpy();d=depth.numpy();Image.fromarray(r[:,:,:3]).save(out/'room-rgb.png');np.save(out/'room-depth.npy',d)
    info={'rgb_shape':list(r.shape),'depth_shape':list(d.shape),'finite_depth_pixels':int(np.isfinite(d).sum()),'depth_min_m':float(np.nanmin(d)),'depth_max_m':float(np.nanmax(d))}
    (out/'capture.json').write_text(json.dumps(info,indent=2)+'\n');print('CAMERA_SMOKE_OK',json.dumps(info),flush=True)
    timeline.stop()
finally:
    app.close()
