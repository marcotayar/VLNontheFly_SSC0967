"""Depth-camera geometry for the simulator adapter; coordinates are ROS optical and ENU."""
import numpy as np


def quaternion_matrix(q):
    x, y, z, w = np.asarray(q, dtype=np.float64)
    n = x*x+y*y+z*z+w*w
    if not np.isfinite(n) or abs(n-1) > .01:
        raise ValueError('invalid unit quaternion')
    x,y,z,w = np.array([x,y,z,w])/np.sqrt(n)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)], [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)], [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def depth_to_world(depth, k, world_position, world_q_body, body_p_camera, body_q_camera, stride=4, minimum=.25, maximum=6.):
    """Use optical Z-depth in metres; return a world-frame float32 XYZ cloud."""
    if depth.ndim != 2 or stride < 1 or not (0 < minimum < maximum):
        raise ValueError('invalid depth or range')
    k = np.asarray(k, dtype=float).reshape(3,3)
    if not np.isfinite(k).all() or min(k[0,0], k[1,1]) <= 0:
        raise ValueError('invalid camera intrinsics')
    world_p_body = np.asarray(world_position, dtype=float)
    camera_offset = np.asarray(body_p_camera, dtype=float)
    if world_p_body.shape != (3,) or camera_offset.shape != (3,) or not np.isfinite(world_p_body).all() or not np.isfinite(camera_offset).all():
        raise ValueError('invalid translation')
    rb = quaternion_matrix(world_q_body); rc = quaternion_matrix(body_q_camera)
    rows, cols = np.indices(depth.shape)
    valid = np.isfinite(depth) & (depth >= minimum) & (depth <= maximum) & (rows % stride == 0) & (cols % stride == 0)
    z = depth[valid]; x = (cols[valid]-k[0,2])*z/k[0,0]; y = (rows[valid]-k[1,2])*z/k[1,1]
    optical = np.column_stack((x,y,z))
    return np.asarray(optical @ (rb @ rc).T + world_p_body + rb @ camera_offset, dtype='<f4')
