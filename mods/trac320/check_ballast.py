"""Verify the packed shop selections, pin axes, mass nodes and open rear deck."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from check import feldwerk, digest, VEHICLE, SCENE
from check_glass import mesh

WEIGHTS = (0, 500, 1000, 1500)


def clip(poly, distance):
    remaining = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        d, e = distance(*a), distance(*b)
        if d >= 0:
            remaining.append(a)
        if (d < 0) != (e < 0):
            remaining.append(tuple(x + (y-x)*d/(d-e) for x, y in zip(a, b)))
    return remaining


def geometry(path, nodes):
    lights = mesh(path, nodes['Fahrlicht_grey'].get('nodeId'))[0]
    measurements = {}
    for kg in WEIGHTS[1:]:
        hook = nodes[f'r3dTow{kg}']
        x0, y0, z0 = map(float, hook.get('translation').split())
        assert hook.get('rotation') == '0 -90 0' and (x0, y0) == (0, .793)
        parts = {}
        for side in 'VH':
            group = nodes[f'FW_Ballast{side}{kg}']
            assert group.get('visibility') == 'false' and len(group) == 4
            parts[side] = {s.get('name'): mesh(path, s.get('nodeId')) for s in group}
        steel = parts['V'][f'BallastV{kg}_steel'][0]
        for h in (.666, .930):
            ring = {(x, z) for x, y, z in steel if abs(y-h) < 1e-6
                    and abs((x-x0)**2 + (z-z0)**2 - .023**2) < 1e-7}
            assert len(ring) == 24, (kg, h, ring)
        clearance = min(p[1] for p in lights) - max(
            p[1] for vertices, _ in parts['V'].values() for p in vertices)
        assert clearance > .075
        # Clip every projected triangle against the deck opening. Checking just
        # the vertices would miss a plate bridging the two sides of the cutout.
        count = 0
        for _, faces in parts['H'].values():
            for triangle in faces:
                poly = [(x, -z) for x, y, z in triangle]
                for plane in (lambda x,d: d-1.530, lambda x,d: 2.047-d,
                              lambda x,d: .16+.18*(d-1.53)/.517-x,
                              lambda x,d: .16+.18*(d-1.53)/.517+x):
                    poly = clip(poly, plane)
                assert not poly, (kg, triangle)
                count += 1
        measurements[kg] = dict(pin_m=[x0,y0,z0], lamp_gap_mm=round(clearance*1000, 2),
                                triangles_clear=count)
    return measurements


def verify(package):
    with ZipFile(package) as archive, TemporaryDirectory() as work:
        root = ET.fromstring(archive.read(VEHICLE))
        scene = ET.fromstring(archive.read(SCENE))
        path = Path(archive.extract(SCENE, work))
        archive.extract(scene.find('Shapes').get('externalShapesFile'), work)
        nodes = {e.get('name'): e for e in scene.find('Scene').iter()}
        dimensions = geometry(path, nodes)
    front = root.find('attacherJoints/attacherJointConfigurations')
    rear = root.find('design10Configurations')
    assert len(front) == len(rear) == 4
    assert root.find('attacherJoints/attacherJoint').get('node') == 'attacherJointBack'
    base = root.findall('base/components/component')
    assert [int(e.get('mass')) for e in base] == [3970, 3800]
    # Static model-space estimate, excluding wheels, fluids and implements.
    axle = scene.find('Scene')[1]
    assert axle.get('name') == 'axisComponent' and base[1].get('centerOfMass') == '0 0 0'
    axle_y = float(axle.get('translation').split()[1])
    results = []
    for i, v in enumerate(WEIGHTS):
        for j, h in enumerate(WEIGHTS):
            data = feldwerk(os.environ['FW'], 'vehicle', package, VEHICLE, '--appearance',
                            '--nodes', '--steps', '10', '--option', f'attacherJoint={i+1}',
                            '--option', f'design10={j+1}')
            assert not data['schema']['mapping_issues']
            app, mapping = data['appearance'], data['schema']['mappings']
            def visible(label):
                return app['nodes'][str(mapping[label])]['visible']
            for name in ('attacherJointFrontArmBottom','attacherJointFrontArmTop','bottomArmFrontHydraulic'):
                assert visible(name) == (v == 0)
            joints = app['groups']['attacherJoint']['options'][i]['joints']
            ref = f'r3dTow{v}' if v else 'attacherJointFront'
            assert [o['node_ref'] for o in joints] == [
                ref, 'trailerAttacherJointBack', 'trailerAttacherJointBackLow'
            ] + ([] if v else ['trailerAttacherJointFront'])
            assert joints[0]['node'] == mapping[ref]
            assert front[i].find('attacherJoint').get('useTopLights') == 'false'
            if v:
                assert joints[0]['kind'] == 'trailer' and mapping[ref] == int(nodes[ref].get('nodeId'))
            # Feldwerk only models component changes in attacherJoint options.
            # Independently sum both native XML contributions on mainComponent.
            assert app['mass_kg'] == 7770 + v
            total = 3970
            moment = [total * float(x) for x in base[0].get('centerOfMass').split()]
            for side, kg, opt in [('V', v, front[i]), ('H', h, rear[j])]:
                assert int(opt.get('price')) == 2*kg
                assert (opt.get('isDefault') == 'true') == (kg == 0)
                for w in WEIGHTS[1:]:
                    assert visible(f'r3dBallast{side}{w}') == (w == kg)
                components = opt.findall('component')
                assert len(components) == int(kg != 0)
                if kg:
                    name = f'r3dMass{side}{kg}'
                    assert components[0].attrib == dict(node='mainComponent', additionalMass=str(kg),
                        additionalMassNode=name, useTotalMassReference='false')
                    assert mapping[name] == int(nodes[name].get('nodeId'))
                    x,y,z = map(float, nodes[name].get('translation').split())
                    assert x == 0 and ((.56 < y < .99 and 2.666 < z < 2.666+.156*kg/500)
                                       if side == 'V' else (1.887 < y < 1.887+.065*kg/500 and -1.49 < z < -.96))
                    total += int(components[0].get('additionalMass'))
                    moment = [a + kg*b for a,b in zip(moment,(x,y,z))]
                if side == 'V':
                    assert all(abs(a/total-b) < 1e-5 for a,b in zip(moment,app['components'][0]['center']))
            assert total + 3800 == 7770 + v + h
            results.append(dict(front=v, rear=h, joint=ref, components_kg_xml=total+3800,
                                components_center_y_m_xml=round((moment[1]+3800*axle_y)/(total+3800),6),
                                chassis_center_m_xml=[round(a/total,6) for a in moment]))
    return dict(sha256=digest(package), cases=len(results), geometry=dimensions, options=results)


if __name__ == '__main__':
    result = verify(Path(sys.argv[1]).resolve())
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + '\n')
    print(result['cases'], 'Gewichtskombinationen geprüft', result['geometry'])
