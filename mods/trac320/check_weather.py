"""Measure UVs, tangent frames and the filtered vehicle mask in the actual ZIP."""
from functools import cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from PIL import Image, ImageStat

import identity
import weather
import wipe
from check_glass import mesh


def outside_cabin(face, bounds):
    # Separating-axis test. A bevel may pass diagonally around a corner,
    # so checking the three box axes alone would report false collisions.
    def cross(a,b):
        x,y,z = a
        u,v,w = b
        return (y*w-z*v, z*u-x*w, x*v-y*u)
    edges = [tuple(x-y for x,y in zip(p,face[i-1])) for i,p in enumerate(face)]
    basis = [(1,0,0),(0,1,0),(0,0,1)]
    axes = basis + [cross(edges[0],edges[1])] + [cross(e,b) for e in edges for b in basis]
    for axis in axes:
        if not any(axis):
            continue
        low = sum(min(a*t,b*t) + abs(t)*2e-6 for t,(a,b) in zip(axis,bounds))
        high = sum(max(a*t,b*t) - abs(t)*2e-6 for t,(a,b) in zip(axis,bounds))
        projected = [sum(x*t for x,t in zip(p,axis)) for p in face]
        if max(projected)<=low or min(projected)>=high:
            return True
    return False


def check_cabin(scene, load, mats):
    """Test both sides of the door skins and posts in their closed pose."""
    counts = {}
    bounds = ((-.866,.866), (1.416,2.917), (-.798,.761))
    for part in ('Kabine','TuerL','TuerR'):
        parent, = scene.findall(f".//TransformGroup[@name='FW_{part}']/..")
        outer = parent.find(f"TransformGroup[@name='FW_{part}']")
        inner = parent.find(f"TransformGroup[@name='FW_{part}Innen']")
        assert inner is not None
        for attr in ('translation','rotation','scale'):
            assert inner.get(attr)==outer.get(attr)
        seen = set()
        for node in inner.findall('Shape'):
            mat = mats[node.get('materialIds')]
            assert mat.get('name').endswith('_dry') and mat.get('customShaderId') is None and not len(mat)
            key = node.get('name').split('_')[1]
            if key in seen:
                continue
            seen.add(key)
            wet = outer.find(f"Shape[@name='{part}_{key}']")
            assert mats[wet.get('materialIds')].get('customShaderId')=='14'
            points, faces = load(node.get('nodeId'))
            for point in points:
                assert all(a-2e-6 <= p <= b+2e-6 for p,(a,b) in zip(point,bounds))
            counts[node.get('name')] = len(faces)
            _, exposed = load(wet.get('nodeId'))
            for face in exposed:
                assert outside_cabin(face,bounds), (part,key,face)
        assert seen==({'lime','pine','black','grey'} if part=='Kabine' else {'lime','pine','rubber'})
    return counts


def check_door_seals(scene, load):
    """Measure shut lines and the continuous gasket faces in Feldwerk world space."""
    def geometry(name):
        return load(scene.find(f".//Shape[@name='{name}']").get("nodeId"))

    gaps = {}
    for sign, side in ((1,'L'),(-1,'R')):
        panel = geometry('Tuer'+side+'_lime')[0]
        rear = max(z for x,y,z in geometry('Kabine_lime')[0] if sign*x>.87 and z<0)
        front = min(z for x,y,z in geometry('Kabine_pine')[0]
                    if sign*x>.87 and y<1.6 and z>.6)
        for end,lo,hi in [('hinten',rear,min(p[2] for p in panel)),
                          ('vorne',max(p[2] for p in panel),front)]:
            gap = round((hi-lo)*1000,2)
            assert 4 <= gap <= 8, (side,end,gap)
            gaps[side+'_'+end] = gap
            # The seal must back the entire gap from below the sill to
            # above the lintel. Require both the exposed and dry faces.
            for name,depth,top in [('Kabine_black',.887,2.932),('KabineInnen_black',.825,2.917)]:
                faces = [f for f in geometry(name)[1]
                         if all(abs(sign*x-depth)<1e-5 and lo-.025<z<hi+.025 for x,y,z in f)]
                assert faces, (side,end,name)
                # The headliner clips the inside at 2.917 m and splits
                # one triangle. Measure coverage independently of topology.
                _,ys,zs = zip(*(p for f in faces for p in f))
                assert min(ys)<1.46 and abs(max(ys)-top)<1e-5 and min(zs)<lo-.008 and max(zs)>hi+.008
                area = sum(abs((b[1]-a[1])*(c[2]-a[2])-(c[1]-a[1])*(b[2]-a[2]))/2
                           for a,b,c in faces)
                assert abs(area-(max(ys)-min(ys))*(max(zs)-min(zs)))<1e-6, (side,end,name,area)
    return gaps


def check_headliner(scene, load, mats):
    """Test the packed underside, including winding and the exposed overhang."""
    liner, = scene.findall(".//TransformGroup[@name='FW_Dachhimmel']/Shape")
    mat = mats[liner.get('materialIds')]
    assert mat.get('name') == 'fw_black_dry' and mat.get('customShaderId') is None and not len(mat)
    _, inside = load(liner.get('nodeId'))
    shell = scene.find(".//Shape[@name='Kabine_black']")
    _, faces = load(shell.get('nodeId'))
    def level(face):
        return all(abs(y - 2.917) < 1e-5 for x,y,z in face)
    rim = [face for face in faces if level(face)]
    assert len(inside) == 18 and len(rim) == 8
    corners = {(round(x,3),round(y,3),round(z,3)) for face in inside for x,y,z in face}
    assert corners == {(x,h,z) for w,h,a,b in [(.86,2.917,-.797,.760),(.59,2.917,-.727,-.255),
                                             (.48,2.958,-.658,-.406)] for x in (-w,w) for z in (a,b)}
    for face in rim:
        xs, _, zs = zip(*face)
        assert min(xs) >= .85999 or max(xs) <= -.85999 or min(zs) >= .75999 or max(zs) <= -.79699
    def area(face):
        (x,_,z),(a,_,b),(c,_,d) = face
        signed = ((a-x)*(d-z)-(b-z)*(c-x))/2
        assert signed > 0  # normal points down towards driver
        return signed
    dry = sum(map(area, inside))
    assert abs(dry - 1.72*1.557) < 1e-5
    assert abs(dry + sum(map(area, rim)) - 1.812*1.722) < 1e-5
    return round(dry, 5)


def dry_mix(tile, load):
    """Mean dirt contribution at a given vehicle dirt load, without snow."""
    # Ignore the bleed margin for mip filtering. The blue channel supplies
    # both the uniform dust and the heavier deposits above the threshold.
    hist = tile.getchannel('B').crop((9, 9, 247, 247)).histogram()
    def weight(value):
        retention = value / 255
        deposit = 2 * max(0, retention - (1 - load))
        return min(1, retention * load + deposit)
    return round(sum(count * weight(i) for i, count in enumerate(hist)) / sum(hist), 4)


def verify(package):
    with ZipFile(package) as archive, tempfile.TemporaryDirectory() as temp:
        scene=ET.fromstring(archive.read(identity.SCENE))
        files={f.get('fileId'):f.get('filename') for f in scene.find('Files')}
        mats={m.get('materialId'):m for m in scene.find('Materials')}
        raw=archive.read(weather.MASK+'.dds')
        assert raw[84:88]==b'DXT1' and struct.unpack_from('<I',raw,28)[0]==12
        assert len(raw)==128+sum(8*max(1,512>>i)*max(1,256>>i) for i in range(12))
        mask=Image.open(BytesIO(raw))
        assert mask.size==(2048,1024)
        assert mask.getextrema()[1]==(255,255)
        ids={}
        for group in scene.find('Scene').iter('TransformGroup'):
            name=group.get('name','')
            if not name.startswith('FW_'):
                continue
            for node in group.findall('Shape'):
                mat=mats[node.get('materialIds')]
                gloss=mat.find('Glossmap')
                uses_mask=gloss is not None and files[gloss.get('fileId')]==weather.MASK+'.png'
                exterior=name[3:] in weather.ZONE
                assert uses_mask==exterior, node.get('name')
                if not exterior:
                    continue
                moving=node.get('name') in ('Frontscheibe_glass','Heckscheibe_glass')
                assert files[mat.get('customShaderId')]==(wipe.SHADER if moving else '$data/shaders/vehicleShader.xml')
                expected=set() if moving else {'detailDiffuse','detailNormal','detailSpecular'}
                assert {m.get('name') for m in mat.findall('Custommap')}==expected
                for item in (mat.find('Texture'),mat.find('Normalmap'),*mat.findall('Custommap')):
                    f=files[item.get('fileId')]
                    assert f.startswith('$data/') and (Path(os.environ['FELDWERK_DATA'])/f[6:]).with_suffix('.dds').exists(),f
                if node.get('name').endswith('_glass'):
                    assert mat.get('alphaBlending')=='true' and files[mat.find('Texture').get('fileId')]=='$data/shared/window_diffuse.png'
                ids[node.get('shapeId')]=node.get('name')
        ballast={n for n in ids.values() if n.startswith('Ballast')}
        assert ballast=={f'Ballast{end}{kg}_{mat}' for end in 'VH' for kg in (500,1000,1500)
                         for mat in ('grey','steel','black','silver')}
        assert 'Doppelscheinwerfer_black' in ids.values()
        assert 'Rahmen_silver' in ids.values()
        assert len(ids)==115+len(ballast) and len([n for n in ids.values() if n.endswith('_glass')])==5
        binary=scene.find('Shapes').get('externalShapesFile')
        assert binary==Path(binary).name
        path=archive.extract(binary,temp)
        scene_path=Path(archive.extract(identity.SCENE,temp))
        @cache
        def load(node):
            return mesh(scene_path,node)
        liner_area=check_headliner(scene,load,mats)
        cabin=check_cabin(scene,load,mats)
        gaps=check_door_seals(scene,load)
        # Read through the editor codec, in an isolated folder.
        weather.streams('read',path,ids,cwd=temp)
        total=0
        for key,name in ids.items():
            b=(Path(temp)/f'weather-{key}.bin').read_bytes()
            count,slots,n,flags,packed=struct.unpack_from('<5I',b,16)
            assert flags==131 and slots==1 and packed==0 and n<65536
            start=60+((2*count+3)//4)*4
            assert len(b)==start+48*n+4
            views=memoryview(b)
            for i,(x,y,z,sign) in enumerate(struct.iter_unpack('<4f',views[start+24*n:start+40*n])):
                normal=struct.unpack_from('<3f',b,start+12*n+i*12)
                assert abs(sign)==1 and abs(x*x+y*y+z*z-1)<1e-5
                assert abs(x*normal[0]+y*normal[1]+z*normal[2])<1e-5
                u,v=struct.unpack_from('<2f',b,start+40*n+i*8)
                assert 0<u<1 and 0<v<1
                chart=int(8*u)+8*int(4*v)
                if name.endswith('_glass'):
                    assert 27<=chart<=30
                else:
                    assert chart//3==weather.ZONE[name.partition('_')[0]]
            total+=n
        dirt={}
        field={}
        for chart in range(31):
            x,y=256*(chart%8),768-256*(chart//8)
            tile=mask.crop((x,y,x+256,y+256))
            wear,_,mud,_=tile.getextrema()
            if chart>=27:
                assert wear==(0,0) and mud[1]<100
                if chart in (27,28):
                    # Wipe corridor at the centre compared to both margins.
                    blue=tile.getchannel('B')
                    assert blue.getpixel((128,128))<min(blue.getpixel((x,128)) for x in (20,235))
            else:
                assert wear[1]>80 and mud[1]-mud[0]>50
                assert dry_mix(tile,0)==0
                field[chart]=dry_mix(tile,.2)
            dirt[chart]=round(ImageStat.Stat(tile).mean[2],2)
        assert min(dirt[i] for i in (0,3,6,9))>dirt[15]>dirt[18]>dirt[21]
        # A lightly dirty tractor must already show dust on the bonnet
        # and cab. The roof stays cleaner than the vertical panels.
        assert min(field[6],field[9]) > .22 > field[15] > .14
        assert field[15] > field[18] > .085 > field[19]
        return dict(sha256=sha256(package.read_bytes()).hexdigest(),geometrien=len(ids),
                    dachhimmel_trocken_m2=liner_area,
                    innenflaechen_trocken=cabin,
                    tuerfugen_mm=gaps,
                    tangenten=total,glasgruppen=5,schmutzmaske_mittelwerte=dirt,
                    schmutzanteil_bei_20_prozent=field)


if __name__=='__main__':
    data=verify(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(data,indent=2)+'\n')
    print(data)
