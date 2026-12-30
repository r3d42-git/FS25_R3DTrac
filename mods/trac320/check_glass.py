"""Measure the one-sided mirror inserts and rear optics in a packed R3D-trac."""
from hashlib import sha256
import identity
import halogen
from io import BytesIO
from PIL import Image
import json
from math import cos, radians, sin
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def mesh(scene, node):
    obj = scene.with_name(node + '.obj')
    subprocess.run([os.environ['FW'], 'obj-export', scene, node, obj],
                   check=True, stdout=subprocess.DEVNULL)
    vertices, faces = [], []
    for line in obj.read_text().splitlines():
        if line.startswith('v '):
            vertices.append(tuple(map(float, line.split()[1:4])))
        elif line.startswith('f '):
            faces.append(tuple(vertices[int(v.split('/')[0])-1] for v in line.split()[1:]))
    assert faces and all(len(f) == 3 for f in faces)
    return vertices, faces


def cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def mirror(side, glass, cover):
    # Inverse of the two mounting angles. Positive depth goes into the housing.
    x0, z0, yaw = (1.2306, .7518, 25.15) if side > 0 else (1.2275, .7512, 24.61)
    c, t = cos(radians(yaw)), sin(radians(yaw))

    def local(point):
        x, y, z = point
        u, w = side*x-x0, z-z0
        return u*c-w*t, y-2.4913, u*t+w*c

    faces = [tuple(map(local, f)) for f in cover if side*f[0][0] > 0]
    assert faces and all(side*cross(a, b, c) < 0 for a, b, c in faces), 'Rückseite sichtbar'
    gap = min(p[2] for f in faces for p in f) - max(local(p)[2] for p in glass)
    assert gap > .003, gap
    count = 0
    for u in range(-93, 94, 3):
        for v in range(-150, 151, 3):
            # Rounded 187 x 302 mm rubber aperture with R27 corners.
            if max(abs(u)-66.5, 0)**2 + max(abs(v)-124, 0)**2 > 27**2:
                continue
            p = (u/1000, v/1000)
            assert any(all(side*cross(f[i-1], f[i], p) <= 1e-10 for i in range(3))
                       for f in faces), ('Offener Spiegel', side, p)
            count += 1
    return dict(abdeckung=count, dreiecke=len(faces), mindestabstand_mm=round(1000*gap, 3))


def optics(parts, side):
    result = {}
    turn = 'litTurnLeft' if side > 0 else 'litTurnRight'
    for name in ['amberGlass', 'rubyGlass', 'litTail', 'litBrake', turn]:
        vertices, faces = parts['Leuchten_'+name]

        def rear(p):
            x, y, z = p
            return side*x > 0 and 1.61 < y < 1.745 and z < -2

        depths = [-1000*z-2150 for x, y, z in filter(rear, vertices)]
        # Only triangles facing the viewer survive rear-view backface culling.
        visible = [-cross(a, b, c)*500000 for a, b, c in faces
                   if all(map(rear, (a, b, c))) and cross(a, b, c) < 0]
        area = sum(visible)
        assert area > (10000 if name.endswith('Glass') else 5000), (name, area)
        if name.endswith('Glass'):
            assert min(depths) >= -.01 and max(depths) > 2
        else:
            assert -20 < min(depths) and max(depths) < -3
        result[name] = dict(projizierte_flaeche_mm2=round(area),
                            tiefe_mm=[round(f(depths), 2) for f in (min, max)])
    return result


def console(parts, side):
    # The two pods share a mesh. Check each rim in world space.
    shell = [p for p in parts['Doppelscheinwerfer_black'][0] if side*p[0] > 0]
    assert len(shell)>100 and abs(min(side*p[0] for p in shell)-.920)<.0001
    assert abs(max(side*p[0] for p in shell)-1.165)<.0001
    glass = [p for p in parts['Leuchten_opticGlass'][0]
             if .92<side*p[0]<1.165 and 2.035<p[1]<2.18 and .89<p[2]<.91]
    for x in (.997,1.106):
        assert len([p for p in glass if abs(side*p[0]-x)<.048])>16
    rim = max(p[2] for p in shell)
    result = {}
    for key, width, x in [('litTop', .107, .997), ('litAux', .089, 1.106)]:
        vertices, faces = parts['Leuchten_'+key]
        selected = [(side*u, v, w) for u, v, w in vertices if side*u > 0]
        lo, hi = min(selected)[0], max(selected)[0]
        assert abs((lo+hi)/2-x) < .0001
        assert min(side*p[0] for p in shell) < lo < hi < max(side*p[0] for p in shell)
        front = max(p[2] for p in selected)
        depth = front-min(p[2] for p in selected)
        gap = rim-front
        assert .004 < gap < .006 and .0011 < depth < .0013
        assert front < min(p[2] for p in glass)
        assert len({p[0] for p in selected if abs(p[2]-front)<.00001})==16
        triangles = [f for f in faces if side*f[0][0] > 0]
        assert triangles and all(cross(*f) > 0 for f in triangles)
        # One continuous rounded rectangle per chamber. Reject gaps in
        # the middle even if the outer bounding box is unchanged.
        height = max(p[1] for p in selected)-min(p[1] for p in selected)
        assert abs(hi-lo-width)<.0001 and abs(height-.122)<.0001
        assert all(2.0469<=p[1]<=2.1691 for p in selected)
        area = sum(cross(*f) for f in triangles)/2
        assert .98*width*height < area < width*height
        assert all(any(all(cross(f[i-1],f[i],(side*x,y))>=-1e-8 for i in range(3))
                       for f in triangles) for y in (2.108+j*.001 for j in range(-60,61)))
        result[key] = dict(rillen_mm=round(depth*1000,3), hinter_rand_mm=round(gap*1000,3), breite_mm=round((hi-lo)*1000,2),
                           hoehe_mm=round(height*1000,2), flaeche_mm2=round(area*1e6,2))
    return result


def indicator(parts, side):
    # Check the luminous bands behind both faces and the fully curved cover.
    result = {}
    for key in ('amberGlass','litTurnLeft' if side>0 else 'litTurnRight'):
        vertices,_ = parts['Leuchten_'+key]
        front = [(side*x,y,z) for x,y,z in vertices if side*x>1.16 and z>.8]
        assert len(front)>200 and all(2.06 < y < 2.165 for x,y,z in front)
        assert len({round(z,5) for x,y,z in front if z>.96})>8
        result[key] = dict(vertices=len(front),x=max(p[0] for p in front),z=max(p[2] for p in front))
    cover,bulb=result.values()
    for axis in ['x','z']:
        assert .002 < cover[axis]-bulb[axis] < .012
    return result


def headlamp_map(archive,root,scene,parts):
    file_id=root.find(f"Files/File[@filename='{halogen.MAP}.png']").get('fileId')
    for key,project in halogen.UV.items():
        mat=root.find(f"Materials/Material[@name='fw_{key}']")
        for layer in ('Texture','Emissivemap'):
            assert mat.find(layer).get('fileId')==file_id
        node=root.find(f".//Shape[@name='Leuchten_{key}']")
        assert node.get('materialIds')==mat.get('materialId')
        obj=scene.with_name(node.get('nodeId')+'.obj')
        uv=[tuple(map(float,line.split()[1:3])) for line in obj.read_text().splitlines()
            if line.startswith('vt ')]
        vertices=parts['Leuchten_'+key][0]
        assert len(uv)==len(vertices)
        for actual,vertex in zip(uv,vertices):
            assert all(abs(a-b)<.00002 for a,b in zip(actual,project(*vertex)))
    data=archive.read(halogen.MAP+'.dds')
    assert data[84:88]==b'DXT1' and int.from_bytes(data[28:32],'little')==9
    img=Image.open(BytesIO(data)).convert('L')
    assert img.size==(256,256)
    center=img.getpixel((128,128))
    assert center>235 and img.getpixel((22,22))<140
    spans=[]
    for i in range(16):
        row=[img.getpixel((16*i+j,62)) for j in range(16)]
        spans.append(max(row)-min(row))
    assert min(spans)>20, spans
    return dict(rillen=len(spans),helligkeit_mitte=center,kontrast_min=min(spans))


def check(package):
    with TemporaryDirectory() as temp, ZipFile(package) as archive:
        scene = Path(archive.extract(identity.SCENE, temp))
        root = ET.parse(scene)
        shapes = root.find('Shapes').get('externalShapesFile')
        assert shapes == Path(shapes).name
        archive.extract(shapes, temp)
        names = ['Aussenspiegel_backing', 'decalMirrorLeftBig', 'decalMirrorRightBig']
        names += ['Leuchten_litTop', 'Leuchten_litAux', 'Doppelscheinwerfer_black', 'Leuchten_opticGlass']
        names += ['Leuchten_'+k for k in ('amberGlass','rubyGlass','litBrake','litTail',
                                           'litTurnLeft','litTurnRight')]
        signals = [root.find(f".//Shape[@name='Leuchten_litTurn{side}']").get("nodeId")
                   for side in ('Left','Right')]
        # Ask Feldwerk to read the actual RGBA array in the packed binary.
        probe = Path(__file__).with_name('check_indicator.lua')
        subprocess.run([os.environ['FW'],'script',scene,probe,'--select',','.join(signals)],
                       check=True, stdout=subprocess.DEVNULL)
        parts = {k: mesh(scene, root.find(f".//Shape[@name='{k}']").get("nodeId")) for k in names}
        profile=headlamp_map(archive,root,scene,parts)
    report = dict(sha256=sha256(package.read_bytes()).hexdigest(),streuglas=profile)
    for side, label in [(1, 'Left'), (-1, 'Right')]:
        report[label] = dict(spiegel=mirror(side, parts['decalMirror'+label+'Big'][0],
                                            parts['Aussenspiegel_backing'][1]),
                             heck=optics(parts, side), konsole=console(parts, side),
                             blinker=indicator(parts, side))
    return report


if __name__ == '__main__':
    data = check(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(data, indent=2)+'\n')
    print(data['Left']['spiegel'], data['Right']['spiegel'])
