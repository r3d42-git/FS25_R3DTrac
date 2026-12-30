"""Measure both wipers from the packaged mesh over the entire animated arc."""
from hashlib import sha256
import json
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from check_glass import mesh
import identity
import simplify


def swept_bounds(points, height, stroke):
    # For pure Z rotation, X/Y extrema occur at an endpoint or on a cardinal
    # axis. Bounding every vertex this way covers all triangles continuously.
    for x, y, _ in points:
        r = hypot(x, height-y)
        start = atan2(x, height-y)
        end = start + radians(stroke)
        for t in (start, end, *(k*pi/2 for k in range(-2, 5) if start < k*pi/2 < end)):
            yield r*sin(t), height-r*cos(t)


def check(package):
    report = {'sha256': sha256(package.read_bytes()).hexdigest()}
    with TemporaryDirectory() as work, ZipFile(package) as archive:
        scene = Path(archive.extract(identity.SCENE, work))
        model = ET.parse(scene)
        shapes = model.find('Shapes').get('externalShapesFile')
        assert shapes == Path(shapes).name
        archive.extract(shapes, work)
        vehicle = ET.fromstring(archive.read(identity.VEHICLE))
        paths = dict(simplify.paths(model.find('Scene')))
        mappings = {e.get('id'): paths[e.get('node')] for e in vehicle.find('i3dMappings')}

        def vertices(node):
            assert node.get('visibility') != 'false' and node.get('nonRenderable') != 'true'
            return mesh(scene, node.get('nodeId'))[0]

        for name, key, pivot, angle, height, sign, pane, radii, states in [
                ('Front', 'wiperFront', '277', 78, 2.825, 1, 'Frontscheibe_glass', (.135, .668), 3),
                ('Heck', 'wiperBack', '487', 76, 2.795, -1, 'Heckscheibe_glass', (.111, .508), 1)]:
            mat=model.find(f"Materials/Material[@name='r3dWipe{name}']")
            assert model.find(f".//Shape[@name='{pane}']").get('materialIds')==mat.get('materialId')
            params=mat.find("CustomParameter[@name='wipeGeometry']").get('value')
            assert all(abs(a-b)<1e-6 for a,b in zip(map(float,params.split()),(height,*radii,radians(angle)),strict=True))
            animation = key+'Animation'
            rain = vehicle.find(f"wipers/wiper[@animName='{animation}']")
            assert len(rain.findall('state')) == states
            motion, = vehicle.findall(f"animations/animation[@name='{animation}']/part")
            shaft = model.find(f".//TransformGroup[@nodeId='{pivot}']")
            carrier = model.find(f".//TransformGroup[@nodeId='{pivot}']/..")
            assert motion.get('node') == key and mappings[key] == pivot
            assert motion.get('startRot') == shaft.get('rotation') == f'0 0 {-angle}'
            assert motion.get('endRot') == f'0 0 {angle}'
            assert not carrier.get('rotation') and not shaft.get('translation')
            glass = vertices(model.find(f".//Shape[@name='{pane}']"))
            surface = max(sign*z for x,y,z in glass)
            px, py, pz = map(float, carrier.get('translation').split())
            assert px == 0 and py == height and abs(sign*pz-surface) < .00001
            parts = {n.get('name'): vertices(n) for n in shaft.iter('Shape')}
            assert len(parts) == 6 and name+'wischer_black' in parts
            lip = parts[name+'blatt_rubber']
            contact = [(x,y) for x,y,z in lip if .0004 < sign*z-surface < .0006]
            assert contact and all(x < 0 for x,y in contact)
            radius = [hypot(x, height-y) for x,y in contact]
            assert all(abs(f(radius)-r) < .0011 for f,r in zip((min, max), radii))
            points = [p for part in parts.values() for p in part]
            gap = min(sign*z-surface for x,y,z in points)
            assert .0004 < gap < .0006, gap
            xs, ys = zip(*swept_bounds(points, height, 2*angle))
            # Free aperture above the bonnet and between the lamp consoles
            # in front, inside the rubber seal and below the rear nameplate.
            half, low, high = (.670, 2.140, 2.878) if sign > 0 else (.525, 2.088, 2.850)
            clearance = min(half-max(xs), half+min(xs), min(ys)-low, high-max(ys))
            assert clearance > .010, (name, clearance)
            if sign < 0:
                marker = carrier.find("TransformGroup[@name='FW_Notausstieg']")
                assert {n.get('name') for n in marker} == {'Notausstieg_exitGreen','Notausstieg_white'}
                decal = [v for n in marker for v in vertices(n)]
                assert all(.0003 < -z-surface < .0025 and y < min(ys) for x,y,z in decal)
            report[name] = dict(winkel_grad=2*angle, regenstufen=states,
                                glasabstand_mm=round(gap*1000, 3),
                                freiraum_mm=round(clearance*1000, 2),
                                kontaktradien_mm=[round(f(radius)*1000) for f in (min, max)])
    return report


if __name__ == '__main__':
    data = check(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(data, indent=2)+'\n')
    print(data)
