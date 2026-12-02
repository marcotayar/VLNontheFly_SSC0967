import json
import math
import re

import numpy as np


REGIONS = ('TOP-LEFT', 'TOP-CENTER', 'TOP-RIGHT', 'MIDDLE-LEFT', 'CENTER',
           'MIDDLE-RIGHT', 'BOTTOM-LEFT', 'BOTTOM-CENTER', 'BOTTOM-RIGHT')


def parse_region_response(text):
    """Parse one complete JSON answer, optionally wrapped in a Markdown fence."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if text.startswith('```'):
        match = re.fullmatch(r'```(?:json)?\s*\n(.*?)\n?```', text, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return None
        text = match.group(1).strip()
    try:
        def reject_duplicates(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError('duplicate key')
                result[key] = value
            return result
        choice = json.loads(text, object_pairs_hook=reject_duplicates)
        if not isinstance(choice, dict):
            return None
        region = choice['region']
        if not isinstance(region, str):
            return None
        region = region.strip().upper()
        if region == 'MIDDLE-CENTER':
            region = 'CENTER'
        if region not in REGIONS and region != 'NONE':
            return None
        confidence = choice['confidence']
        if isinstance(confidence, str):
            if not re.fullmatch(r'(?:0(?:\.\d+)?|1(?:\.0+)?)', confidence.strip()):
                return None
            confidence = float(confidence)
        if type(confidence) not in (int, float) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            return None
        return {'region': region, 'confidence': confidence}
    except (KeyError, TypeError, ValueError):
        return None


def decision(payload, min_confidence):
    try:
        source = json.loads(payload)
        choice = parse_region_response(source['text'])
        if choice is None:
            return None
        region, confidence = choice['region'], choice['confidence']
        sec, ns = source['stamp_sec'], source['stamp_nanosec']
        if (source['prompt_mode'] == 'region' and region in REGIONS and
                min_confidence <= confidence <= 1 and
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
