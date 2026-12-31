"""Audit an R3D-trac build against its inputs. Comparison with another ZIP is optional."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import flashers
import giants_mesh
import identity
import sound

HERE = Path(__file__).resolve().parent


def digest(data):
    return sha256(data).hexdigest()


def audit(folder, prefab, reference=None):
    target = folder/'FS25_R3DTrac.zip'
    inputs = json.loads((folder/'Quellen.json').read_text())
    expected = {name: h for h, name in (line.split() for line in (HERE/'ls22.sha256').read_text().splitlines())}
    assert inputs['LS22'] == expected and inputs['OM366'] == sound.PREFAB_SHA
    files = {'modDesc.xml': 'build.py', identity.VEHICLE: 'giants_vehicle.py + LS22 XML + R3D',
             identity.SCENE: 'giants_scene.py + LS22 I3D + R3D',
             identity.BRAND_ICON: 'R3D42', identity.SHOP: 'Blender', identity.BADGE: 'Blender',
             'r3dDriveHud.dds': 'drive.py', 'textures/r3dHalogen.dds': 'halogen.py',
             'textures/r3dWeather_vmask.dds': 'weather_atlas.py', sound.XML: 'sound.py + OM366'}
    _, clips = sound.prefab_files(prefab)
    with ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        assert ET.fromstring(z.read('modDesc.xml')).findtext('version') == inputs['version']
        scene = ET.fromstring(z.read(identity.SCENE))
        files[scene.find('Shapes').attrib['externalShapesFile']] = 'Feldwerk + LS22 + R3D'
        for name in ('R3DDrive.lua', 'R3DWipe.lua', 'r3dWipeShader.xml', flashers.LIGHT):
            assert z.read(name) == (HERE/name).read_bytes()
            files[name] = 'R3D'
        for name, data in clips.items():
            assert z.read(name) == data
            files[name] = 'OM366'
        for name, checksum in expected.items():
            if name.endswith('.dds'):
                path = 'textures/'+name.replace('fastrac4220','r3dTracBody')
                assert digest(z.read(path)) == checksum, path
                files[path] = 'LS22/'+name
        assert set(z.namelist()) == set(files), set(z.namelist()) ^ set(files)
        hashes = {name: digest(z.read(name)) for name in sorted(files)}

    # The static chassis is sliced out of GIANTS node 338 in body.py.
    # It reaches the scene via the body import, unlike the moving parts.
    shapes = {int(n.get('shapeId')) for n in scene.find('Scene').iter('Shape')}
    base = set(giants_mesh.SOURCE) | {169}
    body = ET.parse(folder/'Aufbau.i3d').find('Shapes')
    imported = {max(base)+1+i: n.get('name') for i,n in enumerate(body)}
    assert shapes == base | set(imported)
    labels = {(int(n.get('shapeId')), n.get('name')) for n in scene.find('Scene').iter('Shape')}
    for sid, name in imported.items():
        if name == 'Blitzersockel_rubber':
            assert all((sid, 'Blitzersockel'+str(i)) in labels for i in range(1,7))
        else:
            assert (sid, name.removeprefix('Holmschalter_') if name.startswith('Holmschalter_r3dDrive') else name) in labels
    frame = [n for n in imported.values() if n.startswith('Rahmen_')]
    assert len(frame) == 5
    info = dict(sha256=digest(target.read_bytes()), version=inputs['version'],
                dateien={n: dict(quelle=files[n],sha256=h) for n,h in hashes.items()},
                geometrien=len(shapes), ls22_knoten=giants_mesh.SOURCE,
                ls22_rahmen_338=frame, tanktrigger=169, aufbau=imported)
    if reference:
        with ZipFile(reference) as other:
            original = {digest(other.read(n)): n for n in other.namelist() if not n.endswith('/')}
        common = {n: original[h] for n,h in hashes.items() if h in original}
        # Only exact copies of verified GIANTS textures may occur in both archives.
        for n in common:
            assert files[n].startswith('LS22/'), n
        info.update(vergleich_sha256=digest(reference.read_bytes()), gleiche_dateien=common)
    return info


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('prefab', type=Path)
    parser.add_argument('--compare', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.folder, args.prefab, args.compare), ensure_ascii=False, indent=2))
