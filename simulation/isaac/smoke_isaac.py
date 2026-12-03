"""Headless Isaac startup check with a procedural scene. No ROS or vehicle."""
from isaacsim import SimulationApp

app = SimulationApp({'headless': True, 'width': 640, 'height': 480})
try:
    from pxr import Gf, UsdGeom, UsdLux
    import omni.usd
    stage = omni.usd.get_context().get_stage()
    room = UsdGeom.Cube.Define(stage, '/World/Target')
    room.CreateSizeAttr(1.0)
    room.AddTranslateOp().Set(Gf.Vec3d(2, 0, .5))
    light = UsdLux.DistantLight.Define(stage, '/World/Light')
    light.CreateIntensityAttr(1200)
    for _ in range(60):
        app.update()
    print('ISAAC_SMOKE_OK: procedural cube and headless rendering updates completed', flush=True)
finally:
    app.close()
