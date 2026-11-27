import json

import numpy as np


REGIONS = ('TOP-LEFT', 'TOP-CENTER', 'TOP-RIGHT', 'MIDDLE-LEFT', 'CENTER',
           'MIDDLE-RIGHT', 'BOTTOM-LEFT', 'BOTTOM-CENTER', 'BOTTOM-RIGHT')


def decision(payload, min_confidence):
    try:
        source = json.loads(payload)
        choice = json.loads(source['text'])
        region, confidence = choice['region'], choice['confidence']
        sec, ns = source['stamp_sec'], source['stamp_nanosec']
        if (source['prompt_mode'] == 'region' and region in REGIONS and
                type(confidence) in (int, float) and min_confidence <= confidence <= 1 and
                type(sec) is int and type(ns) is int and sec >= 0 and 0 <= ns < 10**9):
            return (sec * 10**9 + ns, source['frame_id'], source['image_width'],
                    source['image_height'], REGIONS.index(region))
    except (KeyError, TypeError, ValueError):
        pass
    return None


def rotation(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def surface(points, camera_origin, camera_rotation, k, width, height, cell,
            min_depth, max_depth, min_pixels):
    optical = (points - camera_origin) @ camera_rotation
    valid = np.isfinite(optical).all(axis=1) & (optical[:, 2] > 0)
    xyz, optical = points[valid], optical[valid]
    z = optical[:, 2]
    u = k[0] * optical[:, 0] / z + k[2]
    v = k[4] * optical[:, 1] / z + k[5]
    row, col = divmod(cell, 3)
    inside = ((u >= col * width // 3) & (u < (col + 1) * width // 3) &
              (v >= row * height // 3) & (v < (row + 1) * height // 3))
    z, xyz = z[inside], xyz[inside]
    pixels = v[inside].astype(int) * width + u[inside].astype(int)
    order = np.lexsort((z, pixels))
    if not len(order):
        return None
    visible = order[np.r_[True, np.diff(pixels[order]) != 0]]
    visible = visible[(z[visible] >= min_depth) & (z[visible] <= max_depth)]
    if len(visible) < min_pixels:
        return None
    mid = (len(visible) - 1) // 2
    return xyz[visible[np.argpartition(z[visible], mid)[mid]]]


def approach(origin, target, standoff, limit):
    delta = target[:2] - origin[:2]
    distance = np.linalg.norm(delta)
    if distance <= standoff:
        return None
    goal = origin.copy()
    goal[:2] += delta * (min(limit, distance - standoff) / distance)
    return goal
