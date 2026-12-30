"""Separate painted cabin interiors from the panels exposed to weather."""

# Interior half-spaces at side, front and rear glazing, floor and headliner.
# The two glass skins, the existing dry headliner and the external fittings
# keep their own materials. Coordinates are in the closed cab's rest pose.
PLANES = ((0, 1, .866), (0, -1, -.866), (2, 1, .761), (2, -1, -.798),
          (1, -1, 1.416), (1, 1, 2.917))


def cut(points, axis, sign, limit):
    """Split a convex polygon once. Both sides share the cut vertices."""
    distance = [sign * (p[axis] - limit) for p in points]
    distance = [0 if abs(d) < 1e-6 else d for d in distance]
    if min(distance) >= 0:
        return [], points
    if max(distance) <= 0:
        return points, []
    inside, outside = [], []
    for i, p in enumerate(points):
        a, b = distance[i-1], distance[i]
        if a*b < 0:
            q = points[i-1].lerp(p, a/(a-b))
            q[axis] = limit
            inside.append(q)
            outside.append(q)
        if b <= 0:
            inside.append(p)
        if b >= 0:
            outside.append(p)
    return inside, outside


def append_face(target, poly, normal):
    for i in range(1, len(poly)-1):
        a, b, c = poly[0], poly[i], poly[i+1]
        if (b-a).cross(c-a).dot(normal) > 1e-10:
            target.append((a, b, c, normal))


def split(g):
    # Keep both halves under the same hinge. Do not duplicate or offset
    # faces: a panel crossing a window plane gets a seam at that plane.
    for ((anchor, name), material), tris in list(g.parts.items()):
        if name not in ('TuerL', 'TuerR', 'Kabine') or material == 'glass':
            continue
        inside, outside = [], []
        for tri in tris:
            poly, normal = tri[:3], tri[3]
            scraps = []
            for plane in PLANES:
                poly, scrap = cut(poly, *plane)
                if not poly:
                    outside.append(tri)
                    break
                if scrap:
                    scraps.append(scrap)
            else:
                append_face(inside, poly, normal)
                for scrap in scraps:
                    append_face(outside, scrap, normal)
        if inside:
            assert outside, (name, material)
            tris[:] = outside
            g.parts[(anchor, name+'Innen'), material] = inside
    for anchor, name in ((2, 'Kabine'), (500, 'TuerL'), (510, 'TuerR')):
        for material in ('lime', 'pine'):
            assert g.parts.get(((anchor, name+'Innen'), material)), (name, material)
