"""Static check against nominal wheel cylinders in the Feldwerk OBJ export."""
from pathlib import Path
import math
import json


def clip(poly, limit, sign):
    # Clip each triangle at the tyre's two sidewalls.
    result = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        d, e = sign * (p[0] - limit), sign * (q[0] - limit)
        if d >= 0:
            result.append(p)
        if (d >= 0) != (e >= 0):
            result.append(tuple(a + (b - a) * d / (d - e) for a, b in zip(p, q)))
    return result


def distance(poly, cy, cz):
    # Minimum projected distance to the axle, including edge interiors.
    minimum = math.inf
    signs = []
    for (_, y, z), (_, v, w) in zip(poly, poly[1:] + poly[:1]):
        dy, dz = v - y, w - z
        y -= cy
        z -= cz
        signs.append(y * dz - z * dy)
        t = -(y * dy + z * dz) / max(dy * dy + dz * dz, 1e-20)
        t = max(0, min(1, t))
        minimum = min(minimum, math.hypot(y + t * dy, z + t * dz))
    if signs and (min(signs) > 0 or max(signs) < 0):
        return 0
    return minimum


def check_wings():
    data = json.loads(Path('fahrzeug.json').read_text())
    meshes = json.loads(Path('meshes.json').read_text())
    report = {}
    for front, prefix, cy, cz in [(True, 'FluegelV', .83, 1.494),
                                   (False, 'Heckfluegel', .853, -1.494)]:
        wheels = [c['wheels'][0 if front else 2] for c in data['configurations']]
        radius = max(w['radius'] for w in wheels)
        half = max(w['width'] for w in wheels) / 2
        minimum, rear, bottom = math.inf, math.inf, math.inf
        for key, (name, _) in meshes.items():
            if not name.startswith(prefix):
                continue
            vertices = []
            for line in Path('obj', key + '.obj').read_text().splitlines():
                if line.startswith('v '):
                    x, y, z = map(float, line.split()[1:])
                    vertices.append((abs(x), y, z))
                    rear = min(rear, z)
                    if front or z < -2.30:
                        bottom = min(bottom, y)
                elif line.startswith('f '):
                    poly = [vertices[int(i.split('/')[0])-1] for i in line.split()[1:]]
                    poly = clip(clip(poly, 1-half, 1), 1+half, -1)
                    minimum = min(minimum, distance(poly, cy, cz) - radius)
        if not math.isfinite(minimum) or minimum < .02:
            raise ValueError(f'{prefix} clearance: {minimum} m')
        if not front and not (-2.39 < rear < -2.33 and 1.32 < bottom < 1.41):
            raise ValueError('Rear wing must terminate at the crease below the lamps')
        report[prefix] = dict(radius_m=round(radius, 3), width_m=round(2*half, 3),
                              static_gap_mm=round(minimum*1000, 1), rear_edge_z_m=rear, bottom_y_m=bottom)
    return report
