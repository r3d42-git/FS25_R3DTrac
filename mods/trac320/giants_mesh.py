"""Build the moving parts and collision meshes from the original LS22 scene.

The two rigid merge groups are separated by Feldwerk. A part is expressed in
its new joint's coordinates so its rest position survives changes of pivot.
The seat suspension retains its two weighted joints and both vertex streams.
"""
from collections import defaultdict
import json
from math import cos, dist, floor, radians, sin
from pathlib import Path
from struct import pack, pack_into, unpack_from
import subprocess
from xml.etree import ElementTree as ET

import cabin_mesh

HELPER = ['cargo', 'run', '--quiet', '--offline', '--locked', '--manifest-path',
          Path(__file__).with_name('Cargo.toml'), '--bin', 'giants-mesh', '--']

# Target shape -> LS22 scene node (not the generated shape number).
SOURCE = {
    1: 1, 3: 8, 4: 13, 5: 24,
    49: 114, 50: 123, 51: 124, 52: 130, 53: 131, 54: 137,
    69: 180, 70: 183, 71: 186, 72: 189, 73: 192,
    88: 241, 89: 242, 90: 241, 91: 242,
    115: 301, 117: 302, 119: 303, 120: 306, 122: 307, 125: 316, 132: 313, 137: 327,
    150: 341, 151: 342, 171: 344, 174: 347, 175: 348, 176: 349,
    179: 359, 182: 369, 183: 374, 184: 350,
    185: 4, 186: 6, 187: 7, 188: 9, 189: 11, 190: 12,
    191: 95, 192: 95, 193: 104, 194: 108, 195: 112,
    **{196+i: 140+3*i for i in range(13)},
    211: 212, 212: 213, 213: 215, 214: 239, 215: 240, 216: 240,
    217: 247, 218: 250, **{219+i: 255+i for i in range(12)},
    231: 270, 232: 276, 233: 283, 234: 284, 243: 351, 244: 352, 246: 358,
    247: 361, 248: 362, 250: 368, 251: 371, 254: 228, 255: 229, 256: 231,
}
# One LS22 node spans both halves of each pair. The sign is in vehicle space.
SIDE = {88: 1, 89: 1, 90: -1, 91: -1, 191: -1, 192: 1, 215: 1, 216: -1}
FIXED = {
    1: 1, 3: 4, 4: 4, 5: 1, 51: 26, 53: 26, **dict.fromkeys(range(69, 74), 29),
    88: 4, 89: 22, 90: 4, 91: 22, 115: 57, 117: 57, 119: 57, 120: 22,
    122: 59, 125: 60, 137: 26, 171: 43, 174: 1, 175: 1, 176: 1, 179: 4,
    182: 4, 183: 4, 254: 43, 255: 43,
}
FRAME = {(0, 2): 3, (0, 1): 2, (1, 0): 2, (2, 0): 51, (3, 2): 50}
HITCH = {(0, 2): 26, (5, 0): 26, (0, 1): 27}
ENGINE = {(0, 2): 62, (2, 0): 62, (5, 0): 61, (0, 1): 63, (1, 2): 64}


def transpose(matrix):
    return tuple(zip(*matrix))


def rotate(matrix, vector):
    x, y, z = vector
    return tuple(a*x + b*y + c*z for a, b, c in matrix)


def multiply(a, b):
    return tuple(rotate(transpose(b), row) for row in a)


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def transforms(tree):
    result = {}

    def visit(node, parent, origin):
        x, y, z = map(radians, map(float, node.get('rotation', '0 0 0').split()))
        cx, cy, cz = cos(x), cos(y), cos(z)
        sx, sy, sz = sin(x), sin(y), sin(z)
        matrix = multiply(parent, (
            (cy*cz, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx),
            (cy*sz, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx),
            (-sy, cy*sx, cy*cx)))
        pos = add(origin, rotate(parent, map(float, node.get('translation', '0 0 0').split())))
        if node.tag == 'Shape':
            result[int(node.get('nodeId'))] = (node, matrix, pos)
        for child in node:
            visit(child, matrix, pos)

    visit(tree.find('Scene'), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0))
    return result


def read_mesh(data):
    count, slots, n, flags = unpack_from('<4I', data, 16)
    assert slots == 1 and n < 65536 and count % 3 == 0
    assert flags in (3, 131, 135, 143, 195, 0x1000003)
    assert unpack_from('<4I', data, 32) == (0, n, 0, count)
    uv_sets = (flags & 30).bit_count()
    start = 48 + 4*uv_sets
    indices = unpack_from(f'<{count}H', data, start)
    start += (2*count+3)//4*4
    streams = {}
    for key, width in [('pos', 12), ('norm', 12), ('tan', 16 if flags & 128 else 0),
                       *((f'uv{i}', 8) for i in range(uv_sets)),
                       ('weights', 16 if flags & 64 else 0), ('joints', 4 if flags & 64 else 0)]:
        if width:
            streams[key] = [data[i:i+width] for i in range(start, start+n*width, width)]
            start += n*width
    return flags, indices, streams, data[start:]


def mirror(shape, points, normals):
    # Refit the LS22 glass to the opening in mirrors.py. Keep its curved
    # surface, UVs and winding. The two housings have opposite yaw.
    x, z, angle = (1.2306, .7518, 25.15) if shape == 115 else (-1.2275, .7512, -24.61)
    c, s = cos(radians(angle)), sin(radians(angle))
    matrix = ((c, -s, 0), (0, 0, 1), (-s, -c, 0))
    bounds = [(min(axis), max(axis)) for axis in zip(*points)]
    centre = tuple((lo+hi)/2 for lo, hi in bounds)
    scales = tuple(size/(hi-lo) for (lo, hi), size in zip(bounds, (.200, .016, .319)))
    points = [tuple((v-m)*scale for v, m, scale in zip(p, centre, scales)) for p in points]
    # Apply the inverse transpose of the nonuniform scale to the normals.
    for i, raw in enumerate(normals):
        n = tuple(v/scale for v, scale in zip(unpack_from('<3f', raw), scales))
        length = dist(n, (0, 0, 0))
        normals[i] = pack('<3f', *(v/length for v in n))
    # Seat the 16 mm curved glass inside the lip, 4.3 mm clear of its backing.
    return points, matrix, (x-.0018*s, 2.4913, z-.0018*c)


def collider(tail, offset):
    # LS22 convex attachment. Translation moves the centre and the hull
    # vertices together. Volume, skin width and inertia stay unchanged.
    count, kind, size, marker, n = unpack_from('<5I', tail)
    assert (count, kind, size, marker) == (1, 2, len(tail)-12, 0x46d63)
    assert len(tail) == 76 + 12*n
    result = bytearray(tail)
    for at in (28, *range(76, len(tail), 12)):
        pack_into('<3f', result, at, *add(unpack_from('<3f', tail, at), offset))
    return result


def mesh(shape, data, source, target):
    _, world, origin = source
    _, dest, pivot = target
    flags, indices, streams, tail = read_mesh(data)
    local = [unpack_from('<3f', v) for v in streams['pos']]
    if shape in (115, 117):
        local, world, origin = mirror(shape, local, streams['norm'])
    inv = transpose(dest)
    matrix = multiply(inv, world)
    offset = rotate(inv, tuple(a-b for a, b in zip(origin, pivot)))
    if shape == 256:
        # cabin_mesh trims the plate before moving the pivot.
        matrix, offset = world, (0, 0, 0)
    if shape in (1, 174, 175, 176):
        assert all(abs(matrix[i][i]-1) < 1e-8 for i in range(3))
        tail = collider(tail, offset)
    else:
        assert tail == bytes(4)
    if shape in (89, 91, 151):
        # The target shader uses only UV0.
        streams.pop('uv1')
        streams.pop('uv2', None)
        flags = 131

    points = [add(rotate(matrix, p), offset) for p in local]
    streams['pos'] = [pack('<3f', *p) for p in points]
    for key in ('norm', 'tan'):
        if key in streams:
            streams[key] = [pack('<3f', *rotate(matrix, unpack_from('<3f', v))) + v[12:]
                            for v in streams[key]]
    uv = [unpack_from('<2f', v) for v in streams['uv0']]
    if shape in (122, 171, 254, 255):
        streams['uv0'] = [pack('<2f', u-floor(u), v-floor(v)-1) for u, v in uv]

    groups = defaultdict(list)
    tiles = ENGINE if shape == 132 else HITCH if shape in (50, 52) else FRAME
    for face in zip(*[iter(indices)]*3, strict=True):
        if shape in SIDE:
            sides = {rotate(world, local[j])[0] + origin[0] > 0 for j in face}
            assert len(sides) == 1
            if (SIDE[shape] > 0) not in sides:
                continue
        if shape in (150, 151, 256):
            material = 46  # temporary, split by cabin_mesh
        elif shape in FIXED:
            material = FIXED[shape]
        else:
            tile, = {tuple(map(floor, uv[j])) for j in face}
            material = tiles[tile]
        groups[material].extend(face)

    # Reindex within each subset. This also splits shared seam vertices.
    order = [m for m in (51, 3, 2, 50) if m in groups] or sorted(groups)
    assert len(order) == len(groups) and groups
    keep, out_indices, descriptors = [], [], bytearray()
    for mid in order:
        subset = groups[mid]
        vertices = sorted(set(subset))
        lookup = {v: len(keep)+i for i, v in enumerate(vertices)}
        descriptors += pack('<4I', len(keep), len(vertices), len(out_indices), len(subset))
        descriptors += data[48:48+4*(flags & 30).bit_count()]
        out_indices.extend(lookup[i] for i in subset)
        keep.extend(vertices)
    assert len(keep) < 65536
    centre = tuple((min(a)+max(a))/2 for a in zip(*(points[i] for i in keep)))
    radius = max(dist(centre, points[i]) for i in keep) + .00001
    out = bytearray(pack('<4f5I', *centre, radius, len(out_indices), len(order), len(keep), flags, 0))
    out += descriptors + bytes(2*len(order))
    out += bytes(-len(out) % 4)
    out += pack(f'<{len(out_indices)}H', *out_indices)
    out += bytes(-len(out) % 4)
    for stream in streams.values():
        out += b''.join(stream[j] for j in keep)
    return out + tail, order


def fuel_trigger():
    """A local 72 x 86 x 100 cm trigger around the new filler."""
    sizes = (.72, .86, 1.)
    pos, norm, uv, indices = [], [], [], []
    for axis in range(3):
        for side in (-1, 1):
            start = len(pos)
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                xyz = [0, 0, 0]
                xyz[axis] = side
                xyz[(axis+1) % 3] = 2*u-1
                xyz[(axis+2) % 3] = side*(2*v-1)
                pos.append(tuple(a*b/2 for a, b in zip(xyz, sizes)))
                norm.append(tuple(side if i == axis else 0 for i in range(3)))
                uv.append((u, v))
            indices.extend(start+i for i in (0, 1, 2, 0, 2, 3))
    out = bytearray(pack('<4f5I', 0, 0, 0, dist(sizes, (0, 0, 0))/2, 36, 1, 24, 3, 0))
    out += pack('<4IfI36H', 0, 24, 0, 36, 1., 0, *indices)
    for stream in (pos, norm, uv):
        for vertex in stream:
            out += pack(f'<{len(vertex)}f', *vertex)
    # Convex box with a 4 cm collision margin and unit-mass inertia tensor.
    x, y, z = sizes
    inertia = ((y*y+z*z)/12, 0, 0, 0, (x*x+z*z)/12, 0, 0, 0, (x*x+y*y)/12)
    out += pack('<5I14f', 1, 2, 160, 0x46d63, 8, .04, x*y*z, 0, 0, 0, *inertia)
    for point in sorted(set(pos)):
        out += pack('<3f', *(v-.04 if v > 0 else v+.04 for v in point))
    return out


def build(original: Path, output: Path, fw, target: ET.ElementTree) -> dict[int, list[int]]:
    split = Path('split.i3d')
    operations = Path('split.json')
    operations.write_text(json.dumps([dict(op='split_merge_group', id=i) for i in (338, 295)]))
    fw('apply', original, operations, split)
    tree = ET.parse(split)
    source = transforms(tree)
    dest = {int(n.get('shapeId')): (n, m, p) for n, m, p in transforms(target).values()}
    ids = {k: int(source[v][0].get('shapeId')) for k, v in SOURCE.items()}
    path = split.parent/tree.find('Shapes').get('externalShapesFile')
    data = subprocess.check_output([*HELPER, 'read', path, *map(str, sorted(set(ids.values())))])
    payloads = {}
    at = 0
    while at < len(data):
        sid, size = unpack_from('<2I', data, at)
        payloads[sid] = data[at+8:at+8+size]
        at += 8 + size
    assert at == len(data) and set(payloads) == set(ids.values())

    records, materials = {169: fuel_trigger()}, {169: [1]}
    for k, sid in ids.items():
        records[k], materials[k] = mesh(k, payloads[sid], source[SOURCE[k]], dest[k])
    for k in (150, 151, 256):
        Path(f'cab-{k}.bin').write_bytes(records[k])
    for k, slots in cabin_mesh.trim().items():
        records[k] = Path(f'cab-{k}.bin').read_bytes()
        materials[k] = slots

    raw = bytearray()
    for k, body in sorted(records.items()):
        assert unpack_from('<I', body, 20)[0] == len(materials[k])
        label = dest[k][0].get('name').encode()
        record = pack('<I', len(label)) + label + bytes(-len(label) % 4) + pack('<I', k) + body
        raw += pack('<I', len(record)) + record
    subprocess.run([*HELPER, 'write', output], input=raw, check=True)
    return materials
