"""Fit the GIANTS LS22 cab, low-detail interior and brake to the R3D-trac."""
from collections import defaultdict
import json
from math import floor
from pathlib import Path
from struct import pack, unpack_from


# LS22 colorMask tiles in UV0. LS25 uses one material per subset and
# the same normal map and mask with all coordinates in the base tile.
MATERIAL = {
    (0, 2): 43, (1, 0): 24, (0, -1): 54, (1, -1): 45, (0, 1): 46,
    (2, -1): 59, (4, -1): 80, (6, -1): 44, (7, -1): 81, (5, 0): 48,
    (1, 2): 82, (2, 2): 49, (2, 3): 84,
}
SLOTS = {
    150: list(MATERIAL.values()),
    151: [54, 59, 80, 44, 81, 48, 43, 82, 49],
    256: [46],
}
BRAKE_SOURCE = (-.0995566, 1.73204, .534409)
BRAKE_TARGET = (-.099556, 1.732758, .569427)


def islands(keys, faces, indices):
    """Weld matching positions, optionally keeping UV seams separate."""
    adjacent = defaultdict(list)
    for i in indices:
        for j in faces[i]:
            adjacent[keys[j]].append(i)
    seen = set()
    for i in indices:
        if i in seen:
            continue
        queue = [i]
        seen.add(i)
        for k in queue:
            for j in faces[k]:
                for n in adjacent.pop(keys[j], ()):
                    if n not in seen:
                        seen.add(n)
                        queue.append(n)
        yield queue


def rear_trim(group, points, uv, faces):
    # The right switch panel is welded to the entire rear moulding.
    # Split on its UV seams to retain the shelf, seat rails and upper
    # pillar behind the new switches. selector.py closes the lower recess.
    keys = list(zip(points, uv))
    for patch in islands(keys, faces, group):
        corners = [k for i in patch for k in faces[i]]
        if uv[corners[0]][0] < 3:
            if min(points[k][0] for k in corners) < -.665:
                yield from patch
        else:
            for i in patch:
                if min(points[k][1] for k in faces[i]) < 2.40:
                    yield i


def retired(sid, points, uv, faces):
    keys = [tuple(round(x, 5) for x in p) for p in points]
    for group in islands(keys, faces, range(len(faces))):
        x, y, z = zip(*(points[k] for i in group for k in faces[i]))
        if sid == 256:
            # Local to the original brake pivot. Keep the steel support.
            remove = max(y) < -.08
        elif sid == 151:
            # Complete low-detail islands for the seats, armrests,
            # steering wheel, display, right-hand stalk and screen mount.
            remove = (min(y) > 1.705 and max(y) < 2.50
                      and max(z) < .55 and not (min(x) > 0 and min(z) > .12))
            if min(x) < -.83 and min(y) > 2.2:
                remove = True
        elif min(x) < -.8 and max(x) > .8 and max(z) < -.28 and max(y) > 2.8:
            assert len(group) == 2715
            yield from rear_trim(group, keys, uv, faces)
            continue
        else:
            remove = (
                # Passenger cushions, hinges, headrest and release lever.
                (.298 < min(x) and max(x) < .792 and 1.709 < min(y)
                 and max(y) < 2.224 and -.616 < min(z) and max(z) < -.042)
                # Rear controls and terminal, including the mounting rail.
                or (max(x) < -.51 and 1.96 < min(y) and max(y) < 2.89
                    and max(z) < 0 and not (2.68 < min(y) and max(y) < 2.76)
                    and not (2.42 < min(y) and 2.50 < max(y) < 2.51))
                # Old instrument hood, right stalk, accelerator screws and footplate.
                or (min(y) > 2.16 and max(y) < 2.34 and min(z) > .34)
                or (max(x) < -.099 and min(y) > 2.21 and max(y) < 2.29 and min(z) > .12)
                or (max(x) < -.29 and min(y) > 1.50 and max(y) < 1.52 and min(z) > .31)
                or (.09 < min(x) and max(x) < .21 and 1.58 < min(y)
                    and max(y) < 1.65 and .40 < min(z) and max(z) < .55)
                # Inset DIN radio. Keep the surrounding vents and headliner.
                or (min(x) > -.525 and max(x) < -.44 and min(y) > 2.895
                    and max(y) < 2.98 and min(z) > -.30 and max(z) < .12)
            )
        if remove:
            yield from group


def convert(sid, steps):
    path = Path(f'cab-{sid}.bin')
    data = path.read_bytes()
    count, slots, n, flags, compression = unpack_from('<5I', data, 16)
    assert slots == 1 and flags == 131 and not compression and count % 3 == 0
    assert unpack_from('<4I', data, 36) == (0, n, 0, count) and data[56:60] == bytes(4)
    indices = unpack_from(f'<{count}H', data, 60)
    faces = list(zip(*[iter(indices)] * 3, strict=True))
    start = 60 + (count * 2 + 3) // 4 * 4
    points = [unpack_from('<3f', data, start + k * 12) for k in range(n)]
    uv = [unpack_from('<2f', data, start + n * 40 + k * 8) for k in range(n)]
    assert data[start + n * 48:] == bytes(4)
    removed = set(retired(sid, points, uv, faces))
    subsets = {mid: [] for mid in SLOTS[sid]}
    tiles = [(floor(u), floor(v)) for u, v in uv]
    for i, face in enumerate(faces):
        if i in removed:
            continue
        tile, = {tiles[k] for k in face}
        mid = MATERIAL[tile]
        if sid == 150:
            corners = [points[k] for k in face]
            if mid == 46 and all(.70 < abs(x) < .84 and 1.48 < y < 1.485 and -.16 < z < .30
                                 for x, y, z in corners):
                steps.append(corners)
                continue
            # The retained stalk has a black grip. The two moulding
            # colours (44 and 81) are matched globally in cab_controls.
            if mid == 81 and all(x > .115 and y > 2.21 for x, y, z in corners):
                mid = 24
        subsets[mid].extend(face)

    # Reindex each material separately, retaining the original split
    # normals, tangents and handedness. Slot names are empty in v10.
    keep, indices = [], []
    desc = bytearray()
    for subset in subsets.values():
        assert subset, sid
        local = sorted(set(subset))
        lookup = {v: len(keep) + i for i, v in enumerate(local)}
        desc += pack('<4I', len(keep), len(local), len(indices), len(subset)) + data[52:56]
        indices.extend(lookup[v] for v in subset)
        keep.extend(local)
    assert len(keep) < 65536
    expected = {150: 14197, 151: 1023, 256: 48}
    assert len(indices) == expected[sid] * 3, (sid, len(indices) // 3)
    centre = unpack_from('<3f', data)

    def position(p):
        if sid == 256:
            return tuple(v + a - b for v, a, b in zip(p, BRAKE_SOURCE, BRAKE_TARGET))
        if sid == 150:
            # Lower the shelf with both rear speaker grilles.
            x, y, z = p
            weight = max(0, min(1, (.54-abs(x))/.1, (y-2.79)/.085, (-z-.32)/.14, (.77+z)/.1))
            return x, y - .026 * weight, z
        return p

    out = bytearray(pack('<3f', *position(centre)) + data[12:16])
    out += pack('<5I', len(indices), len(subsets), len(keep), flags, compression)
    out += desc + bytes(2 * len(subsets))
    out += bytes(-len(out) % 4)
    out += pack(f'<{len(indices)}H', *indices)
    out += bytes(-len(out) % 4)
    for k in keep:
        out += pack('<3f', *position(points[k]))
    for offset, width in ((12, 12), (24, 16)):
        at = start + n * offset
        for k in keep:
            out += data[at + k * width:at + (k + 1) * width]
    for k in keep:
        u, v = uv[k]
        a, b = tiles[k]
        out += pack('<2f', u - a, v - b - 1)
    path.write_bytes(out + bytes(4))
    return list(subsets)


def trim() -> dict[int, list[int]]:
    steps = []
    materials = {sid: convert(sid, steps) for sid in SLOTS}
    assert len(steps) == 28
    Path('steps.json').write_text(json.dumps(steps))
    return materials
