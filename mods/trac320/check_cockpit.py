"""Audit the packaged cockpit against the supplied GIANTS LS22 4220 directory."""
import hashlib
import json
import math
from pathlib import Path
import sys
import subprocess
import os
from paint import PRESETS
from cab_controls import DRIVE_SWITCHES, LABEL_OFFSET, LIGHT_SWITCHES, TOGGLE_OFF, pillar
import dashlight
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from identity import SCENE, VEHICLE
from check_glass import cross, mesh
from instruments import GAUGES, point, C, S, lamp_position
from trac_controls import SIGNALS, PORTS, AUX


def resolve(model, path):
    root, rest = path.split('>')
    node = model.find('Scene')[int(root)]
    for k in rest.split('|') if rest else ():
        node = node[int(k)]
    return node


def vector(node, key='translation'):
    return tuple(map(float, node.get(key, '0 0 0').split()))


def anchors(nodes, original):
    # LS22 steering, seat and pedal anchors in the cab's rest pose. The
    # steering wheel and seat mount are rounded to the nearest millimetre.
    for target, source in [('146','85'), ('285','216'), ('287','223'),
                           ('289','225'), ('326','230')]:
        for key in ('translation', 'rotation'):
            assert math.dist(vector(nodes[target],key),vector(original[source],key)) < .001, target
    # The new brake pivot is farther forward. Its IK target stays put.
    def foot(index, pedal, target):
        return tuple(a+b for a,b in zip(vector(index[pedal]), vector(index[target]), strict=True))
    assert math.dist(foot(nodes,'327','328'),foot(original,'231','232')) < .001
    assert math.dist(vector(nodes['328'],'rotation'),vector(original['232'],'rotation')) < .005
    assert vector(nodes['327']) == (-.099556,1.732758,.569427)
    assert original['344'].get('skinBindNodeIds') == '305 225'
    assert nodes['550'].get('skinBindNodeIds') == '556 289'
    assert nodes['550'].get('shapeId') == '171'
    for parent, children in [('146',[147]), ('147',[148]), ('285',[287,289]),
                             ('287',[288]), ('324',[325,326]), ('327',[328]),
                             ('332',[333,339]), ('333',[334,335,336,337,338]),
                             ('339',[340]), ('419',[420]), ('420',[421])]:
        assert all(nodes[str(i)] in nodes[parent] for i in children), parent
    # The new passenger seat, driver position and hand grip are project geometry.
    for i, position, rotation in [
            ('148',(-.183,-.016,.008),(0,180,87.2)), ('288',(0,1.932,-.334),(0,0,0)),
            ('332',(.55,1.873,-.392),(0,0,0)), ('333',(0,0,0),(0,0,0)),
            ('334',(0,-.064,0),(0,0,0)), ('335',(.116,.206,.36),(-21,-90,0)),
            ('336',(-.15,.205,.394),(-33,90,0)), ('337',(-.121,-.37,.619),(0,0,0)),
            ('338',(.084,-.37,.619),(0,0,0)), ('339',(-.028,.869,-.076),(158,0,180))]:
        assert vector(nodes[i]) == position and vector(nodes[i],'rotation') == rotation, i
    camera = nodes['340']
    assert camera.tag == 'Camera' and float(camera.get('nearClip')) == .1
    assert float(camera.get('fov')) == 54.4322 and vector(camera) == (0,0,0)
    for i in range(14):
        cover = nodes[str(207+3*i)]
        old = original[str(137+3*i)]
        assert cover.get('name') == old.get('name')
        assert math.dist(vector(cover),vector(old)) < .000001


def surface_depth(faces, point, sign):
    # Intersect the XY location of a marking with its supporting mesh.
    # Return the frontmost surface along the local viewing axis in mm.
    depths=[]
    for a,b,c in faces:
        area=cross(a,b,c)
        if abs(area)<1e-14:
            continue
        weights=[cross(u,v,point)/area for u,v in ((b,c),(c,a),(a,b))]
        if min(weights)>=-1e-6:
            depths.append(1000*sign*sum(w*p[2] for w,p in zip(weights,(a,b,c))))
    assert depths, ('Marking outside supporting surface',point)
    return max(depths)


def pillar_coordinates(point):
    x,y,z = (1000*v for v in point)
    return -358-z, y-2672, x+644-.162*(y-2700)+.148*(z+358)


def decals(scene, nodes):
    # All three old atlases, their meshes and the obsolete motor badges are gone.
    assert not {'150','286','453','460','502','503','504','512','513','514','425',
                '422','424','426','427','428','445','447','491'}.intersection(nodes)
    counts={}
    distances=[]
    for index,(cx,cy,cz) in enumerate(PORTS):
        parent=nodes[str(207+3*index)]
        assert parent.get('name').endswith('_cover')
        assert str(208+3*index) not in nodes
        obj=parent.find(f"TransformGroup[@name='FW_Anschluss{index+1}']/Shape")
        vs,faces=mesh(scene,obj.get('nodeId'))
        _,cover=mesh(scene,parent.get('nodeId'))
        sign=1 if cz>0 else -1
        for x,y,z in set(vs):
            assert abs(1000*x-cx)<10.5 and abs(1000*y-cy)<10.5
            gap=1000*z*sign-surface_depth(cover,(x,y),sign)
            assert .15<gap<.25, (index+1,z,gap)
            distances.append(gap)
        for a,b,c in faces:
            assert ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))*cz>0
        counts[parent.get('name')]=len(faces)
    assert len(counts)==14
    assert nodes['486'].find("TransformGroup[@name='FW_Notausstieg']") is not None
    stalk=nodes['421']
    assert stalk.tag=='TransformGroup' and stalk.get('shapeId') is None
    grip=stalk.find("TransformGroup[@name='FW_Blinkstock']")
    assert {n.get('name') for n in grip}=={'Blinkstock_black','Blinkstock_rubber','Blinkstock_dialPrint'}
    body=mesh(scene,grip.find("Shape[@name='Blinkstock_black']").get('nodeId'))[0]
    arrows=mesh(scene,grip.find("Shape[@name='Blinkstock_dialPrint']").get('nodeId'))[0]
    assert min(x for x,y,z in body)<-.18 and max(x for x,y,z in body)>-.03
    front=min(z for x,y,z in body if x<-.12)
    assert all(-.165<x<-.141 and 2.240<y<2.258 and .0005<front-z<.0007 for x,y,z in arrows)
    return counts, [round(v,3) for v in (min(distances),max(distances))]


def lighting(vehicle,model,scene):
    def lookup(ref):
        path=vehicle.find(f"i3dMappings/i3dMapping[@id='{ref}']").get("node")
        obj=model.find("Scene")[0]
        for k in path.removeprefix('0>').split('|'):
            parent=obj
            obj=obj[int(k)]
        mat=model.find("Materials/Material[@materialId='"+obj.get('materialIds')+"']")
        return parent,obj,mat

    channels={}
    for item in vehicle.findall('lights/defaultLights/defaultLight'):
        ref=item.get('node')
        if not ref.startswith(('r3dGlow','r3dcab')):
            continue
        parent,obj,mat=lookup(ref)
        assert obj.get('visibility')=='false' and item.get('toggleVisibility')=='true'
        assert mat.get('emissiveColor') and len(mat.get('emissiveColor').split())==4
        if ref.startswith('r3dGlow'):
            assert obj.get('shapeId')==parent.get('shapeId')
            assert parent.get('name') in dashlight.NIGHT and item.get('lightTypes')=='0 3'
            if parent.get('name').startswith(('Dachradio_','Holmschalter_')):
                assert obj.get('translation')=='0.00016 0 0'
                assert mat.get('emissiveColor')==dashlight.NIGHT[parent.get('name')]
                assert parent.get('visibility')!='false'
        channels[ref]=item.get('lightTypes')
    assert len(channels)==len(dashlight.NIGHT)+2
    assert channels['r3dcabDipped']=='0' and channels['r3dcabBeam']=='3'
    for part in ('readout','dialPrint','ochre','ivory'):
        assert channels['r3dGlowDachradio'+part]==channels['r3dGlowInstrumentedialPrint']
    assert channels['r3dGlowHolmschalterdialPrint']==channels['r3dGlowDachradiodialPrint']
    _,labels,_=lookup('r3dGlowHolmschalterdialPrint')
    lettering,_=mesh(scene,labels.get('nodeId'))
    expected_rows={r[0]-LABEL_OFFSET for r in (*LIGHT_SWITCHES,*DRIVE_SWITCHES)}
    found_rows=set()
    for u,v,depth in map(pillar_coordinates,lettering):
        row=min(expected_rows,key=lambda r:abs(v-r))
        assert 1.24<depth<1.28 and abs(v-row)<4 and abs(u)<20
        found_rows.add(row)
    assert found_rows==expected_rows
    panel=model.find(".//TransformGroup[@name='FW_Holmschalter']")
    for row,_,name in DRIVE_SWITCHES:
        shape=panel.find(f"Shape[@name='{name}']")
        assert shape.get('visibility')=='false' and shape.get('castsShadows')=='false', name
        assert vehicle.find(f"lights/defaultLights/defaultLight[@node='{name}']") is None
        mat=model.find(f"Materials/Material[@materialId='{shape.get('materialIds')}']")
        assert mat.get('emissiveColor')==dashlight.DRIVE_LAMPS[name], name
        points,_=mesh(scene,shape.get('nodeId'))
        footprint=[math.hypot(u+14,v-row) for u,v,_ in map(pillar_coordinates,points)]
        assert 6.99<max(footprint)<7.01, name
        assert all(2.89<d<3.16 for _,_,d in map(pillar_coordinates,points)), name
        toggle=model.find(f".//TransformGroup[@name='FW_{name}Toggle']")
        pivot=tuple(map(float,toggle.get('translation').split()))
        assert math.dist(pivot,pillar(13,row,6))<.000001, name
        assert tuple(map(float,toggle.get('rotation').split()))==(0,0,TOGGLE_OFF), name
        assert {obj.get('name') for obj in toggle}=={name+'Toggle_silver',name+'Toggle_black'}, name
        channels[name]='driveState'
    lights=vehicle.find('lights/dashboards')
    assert lights.find("dashboard[@node='r3d_Defaultlight_decals']") is None
    for (row,_),ref,mode in zip(LIGHT_SWITCHES,('r3dSignalWorkFront','r3dSignalWorkRear','r3dSignalBeacon'),('2','1',None),strict=True):
        item=lights.find(f"dashboard[@node='{ref}']")
        _,lamp,material=lookup(ref)
        assert material.get('customShaderVariation')=='staticLight'
        for u,v,depth in map(pillar_coordinates,mesh(scene,lamp.get('nodeId'))[0]):
            assert 2.125<depth<3 and abs(v-row)<10 and abs(u+14)<10, (ref,u,v,depth)
        assert item.get('displayType')=='EMITTER' and item.get('lightTypes')==mode
        assert item.get('valueType')==('lightState' if mode else 'beaconLight')
        assert float(item.get('intensity'))>float(item.get('inactiveIntensity'))
        channels[ref]=mode or 'beaconLight'
    for old,ref,color in AUX:
        _,obj,mat=lookup(ref)
        assert obj.get('name')==('Lenkwahl_' if ref=='r3dSteeringScale' else 'Meldeleuchten_')+ref
        assert mat.find("CustomParameter[@name='emitColor']").get('value')==color+' 1'
    assert lights.find("dashboard[@node='r3dHazardButton']") is None
    assert lights.find("dashboard[@node='r3dSignalHazard']").get('valueType')=='turnLightHazard'
    assert len(vehicle.findall(".//dashboard[@node='r3dSteeringScale']"))==2
    arrows=[]
    for side,sign in [('Left',1),('Right',-1)]:
        ref='r3dcab'+side
        item=vehicle.find(f"lights/turnLights/turnLight{side}[@node='{ref}']")
        assert item.get('uvSlotIndex')=='1' and float(item.get('intensity'))>1
        parent,obj,mat=lookup(ref)
        assert mat.get('customShaderVariation')=='staticLight_vertex'
        assert mat.find("CustomParameter[@name='blinkSimple']").get('value')=='1 0'
        arrows.append(obj.get('nodeId'))
        points,_=mesh(scene,arrows[-1])
        assert all(sign*x>.012 for x,y,z in points)
        channels[ref]=side
    subprocess.run([os.environ['FW'],'script',scene,Path(__file__).with_name('check_dash.lua'),
                    '--select',','.join(arrows)],check=True,stdout=subprocess.DEVNULL)
    return channels


def hood_badges(scene, model):
    # Test the actual letter surfaces in the packed scene. Project both sides
    # onto a common plane, undoing the hood slope and opposite reading axes.
    areas = {}
    for number in ('180', '210', '235', '320'):
        group = model.find(f".//TransformGroup[@name='FW_Typ{number}']")
        assert group.get('visibility') == ('true' if number=='180' else 'false')
        faces = group.findall(f"Shape[@name='Typ{number}_letter']")
        assert len(faces)==1 and len(group)==len(PRESETS)+1
        assert group.find(f"Shape[@name='Typ{number}_grey']") is not None
        assert len({n.get('shapeId') for n in group if '_letter' in n.get('name')})==1
        points,triangles=mesh(scene,faces[0].get('nodeId'))
        assert all(abs(abs(x)-.449)<.00001 for x,y,z in points)
        sides=[]
        for side in (-1,1):
            area=0
            projected=set()
            for a,b,c in triangles:
                if a[0]*side<0:
                    continue
                assert b[0]*side>0 and c[0]*side>0
                normal=(b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1])
                assert normal*side>0
                area+=abs(normal)*.5
                for x,y,z in (a,b,c):
                    projected.add((side*(1.493-z), y+.016*(z-1.493)))
            assert .009<area<.012
            sides.append((projected,area))
        for left,right in (sides,sides[::-1]):
            assert all(any(math.dist(p,q)<.00002 for q in right[0]) for p in left[0])
            assert abs(left[1]-right[1])<.000001
        areas[number]=[round(v*1e6,1) for _,v in sides]
    assert len({v[0] for v in areas.values()})==4
    return areas


def interior(scene,nodes):
    lod={}
    for i,total in [('482',14197),('483',1023)]:
        points,faces=mesh(scene,i)
        assert len(faces)==total,(i,len(faces))
        lod[i]=total
        # The plastic border shares the same footprint. Check only the original
        # stamped metal slot, retaining the surrounding floor and trim.
        slots=nodes[i].get('materialIds').split(',')
        assert '47' not in slots, 'Old seat upholstery'
        face_slots=[]
        for line in scene.with_name(i+'.obj').read_text().splitlines():
            if line.startswith('usemtl '):
                slot=slots[int(line.strip().split('_')[-1])]
            elif line.startswith('vt '):
                u,v=map(float,line.split()[1:3])
                assert 0<=u<=1 and -1<=v<=0, (i,u,v)
            elif line.startswith('f '):
                face_slots.append(slot)
        assert not any(mat=='46' and all(.70<abs(x)<.84 and 1.48<y<1.485 and -.16<z<.30
                       for x,y,z in face) for face,mat in zip(faces,face_slots,strict=True)), i
        if i=='482':
            # Project the wiper symbol onto the retained LS22 stalk.
            print_node=next(k for k,n in nodes.items() if n.get('name')=='Wischstock_dialPrint')
            lettering,_=mesh(scene,print_node)
            stalk=[f for f in faces if all(.10<x<.24 and 2.21<y<2.30 and .10<z<.20 for x,y,z in f)]
            gaps=[-1000*z-surface_depth(stalk,(x,y),-1) for x,y,z in lettering]
            assert .5<min(gaps)<=max(gaps)<1.0, (min(gaps),max(gaps))
            # The wheel hub overlaps the centre of the original steering
            # column. Both distances are taken along the steering axis.
            wheel=nodes['146']
            angle=math.radians(vector(wheel,'rotation')[0])
            c,s=math.cos(angle),math.sin(angle)
            def axial(vertices):
                x0,y0,z0=vector(wheel)
                for x,y,z in vertices:
                    radius=math.hypot(x-x0,s*(y-y0)+c*(z-z0))
                    h=c*(y-y0)-s*(z-z0)
                    if radius<.002 and -.14<h<0:
                        yield h
            hub=next(k for k,n in nodes.items() if n.get('name')=='Handrad_black')
            overlap=max(axial(points))-min(axial(mesh(scene,hub)[0]))
            assert .008<overlap<.009, overlap
            assert not any(all(-.62<x<-.52 and 2.07<y<2.12 and -.68<z<-.59
                               for x,y,z in face) for face in faces), 'Rear console cap'
            # Only the narrow supporting arm remains within the old plate.
            support=[x for f,slot in zip(faces,face_slots,strict=True) if slot=='46'
                     and all(.09<x<.21 and 1.58<y<1.65 and .47<z<.55 for x,y,z in f)
                     for x,y,z in f]
            assert support and all(.123<x<.135 for x in support)
            grilles=[face for face,slot in zip(faces,face_slots,strict=True) if slot=='84']
            assert len(grilles)==480
            for side in (-1,1):
                front=[f for f in grilles if all(.54<x*side<.68 and 2.84<y<2.88
                                                and .23<z<.37 for x,y,z in f)]
                rear=[f for f in grilles if all(.27<x*side<.41 and 2.85<y<2.95
                                               and -.62<z<-.51 for x,y,z in f)]
                assert len(front)==len(rear)==120,(side,len(front),len(rear))
    return lod, round(1000*overlap,3), [round(v,3) for v in (min(gaps),max(gaps))]


def verify(source, package, scene):
    base=ET.parse(source/'fastrac4220.i3d')
    with ZipFile(package) as archive:
        assert not any('interioradditions' in name.lower() for name in archive.namelist())
        assert not any('decals' in name.lower() for name in archive.namelist())
        model=ET.fromstring(archive.read(SCENE))
        assert not any(b'jcb' in archive.read(f).lower() for f in archive.namelist() if f.endswith('.xml'))
        for f in (SCENE,model.find('Shapes').get('externalShapesFile')):
            archive.extract(f,scene.parent)
        vehicle=ET.fromstring(archive.read(VEHICLE))
        assert vehicle.findtext('storeData/brand')=='TRIORD'
        desc=ET.fromstring(archive.read('modDesc.xml'))
        previews=(desc.findtext('iconFilename'),vehicle.findtext('storeData/image'))
        assert len(set(previews))==2
        original_image='e6e945476dafd9508bba01e7a6a9bfb76870fa4db1af4635b8a00ab8e59c1f3d'
        for name in previews:
            data=archive.read(name)
            assert data.startswith(b'DDS ') and hashlib.sha256(data).hexdigest()!=original_image, name
        for suffix in ('normal','vmask'):
            for stem in ('','Interior','Engine'):
                texture=f'{stem}_{suffix}.dds'
                assert archive.read('textures/r3dTracBody'+texture)==(source/('fastrac4220'+texture)).read_bytes()
    def index(root):
        return {n.get('nodeId'):n for n in root.find('Scene').iter() if n.get('nodeId')}
    nodes=index(model)
    original=index(base)
    anchors(nodes,original)
    for i,name in [('332','Beifahrersitz'),('285','Seitenpult')]:
        assert nodes[i].find(f"./TransformGroup[@name='FW_{name}']") is not None, name
    for i in (549,551,582,*range(290,322),403,*range(406,413),450):
        assert str(i) not in nodes, i
    assert not {'indicatorSkinned','boltDecal'}.intersection(n.get('name') for n in model.iter('Shape'))
    refs={m.get('id'):resolve(model,m.get('node')) for m in vehicle.find('i3dMappings')}
    obsolete={'key','hazardLight','switchCrabSteering','interiorDecal','iconArm',
              'mainJoystickRot','throttle','player_rightHand','dashboardTurnL','dashboardTurnR',
              'dashboardLights','dashboardFullbeam','dashboardHazard','parkDecalMain',
              'iconWorklightFront_decals','iconWorklightBack_decals','iconBeaconlight_decals','cabinDecalLight'}
    assert not obsolete.intersection(refs)
    for i in ('148','285','288','326','327','328','332','334','335','336','337','338','340','420'):
        assert refs[nodes[i].get('name')] is nodes[i], i
    indicator=vehicle.find("lights/dashboards/dashboard[@node='indicator']")
    assert indicator.get('displayType')=='ROT' and indicator.get('valueType')=='turnLight'
    assert vector(indicator,'minRot')==(0,0,-10) and vector(indicator,'maxRot')==(0,0,10)
    assert not any('decal' in m.get('name','').lower() for m in model.find('Materials'))
    def xyz(obj):
        return tuple(map(float,obj.get('translation').split()))
    def add(a,b):
        return tuple(x+y for x,y in zip(a,b,strict=True))
    for ref,centre in [('r3dDriveLever',(-.316,2.174,.053)),('r3dHandThrottle',(-.286,2.065,-.081))]:
        axis=refs[ref]
        assert axis in nodes['285'] and not axis.get('rotation')
        assert math.dist(add(xyz(nodes['285']),xyz(axis)),centre)<.00001
        assert all(math.dist(add(xyz(shape),centre),(0,0,0))<.00001 for shape in axis.findall('Shape'))
    grip=refs['r3dRightGrip']
    lever=refs['r3dDriveLever']
    assert grip in lever and vehicle.find(".//target[@ikChain='rightArm']").get('targetNode')=='r3dRightGrip'
    knob=lever.find("Shape[@name='Fahrhebel_black']")
    vertices_knob=mesh(scene,knob.get('nodeId'))[0]
    pivot=add(xyz(nodes["285"]),xyz(lever))
    for coord,values in zip(add(pivot,xyz(grip)),zip(*vertices_knob),strict=True):
        assert min(values)<coord<max(values)
    assert not {'401','402','429','430','449'}.intersection(nodes)
    assert not any(n.get('name','').startswith('Parktafel_') for n in nodes.values())
    dial=refs['r3dSteeringDial']
    plate=model.find(".//TransformGroup[@name='FW_Lenkwahl']")
    mount=model.find(".//TransformGroup[@name='FW_LenkwahlGriff']")
    assert dial in mount and refs['r3dSteeringScale'] in plate
    assert xyz(mount)==xyz(plate)==(-.666,2.454,-.363) and mount.get('rotation')==plate.get('rotation')
    tip=dial.find("Shape[@name='LenkwahlGriff_ochre']").get('nodeId')
    marks=mesh(scene,refs['r3dSteeringScale'].get('nodeId'))[0]
    steering=vehicle.findall("crabSteering/dashboards/dashboard[@node='r3dSteeringDial']")
    assert [(s.get('states'),s.get('maxRot')) for s in steering]==[('1','22.5'),('2','-22.5'),('3','67.5'),('4','-67.5')]
    # Pose each state using the packaged angles. Project the closest tick
    # onto the pillar plane and allow for the inclination of the mounting.
    pose=ET.parse(scene)
    probe=scene.with_name('Lenkwahl.i3d')
    for mode in steering:
        angle=mode.get('maxRot')
        pose.find(".//TransformGroup[@name='r3dSteeringDial']").set('rotation',angle+' 0 0')
        pose.write(probe,encoding='utf-8',xml_declaration=True)
        points,_=mesh(probe,tip)
        probe.with_name(tip+'.obj').unlink()
        arrow=max(points,key=lambda p:math.dist(p,xyz(mount)))
        tick=min(marks,key=lambda p:math.dist(arrow,p))
        assert .023<math.dist(arrow,tick)<.024, (angle,arrow,tick)
        u,v,_=pillar_coordinates(tick)
        a=math.radians(float(angle))
        assert math.dist((u,v),(5-21.5*math.sin(a),-218+21.5*math.cos(a)))<2.5, (angle,u,v)
    liner=model.find(".//Shape[@name='Heckpolster_grey']")
    assert any(-.8<x<-.52 and 1.905<y<1.907 and -.7<z<-.3 for x,y,z in mesh(scene,liner.get('nodeId'))[0])
    seat_parts = [n for n in nodes.values() if n.get('name','').startswith(('Fahrersitz_', 'Beifahrersitz_'))]
    materials = {m.get('materialId'):m for m in model.find('Materials')}
    for part in seat_parts:
        mat = materials[part.get('materialIds')]
        rgb = tuple(map(float, mat.get('diffuseColor').split()[:3]))
        assert max(rgb)<.16, (part.get('name'),rgb)
    lever, = [n for n in seat_parts if n.get('name')=='Fahrersitz_seatLever']
    assert materials[lever.get('materialIds')].get('diffuseColor')=='0.045 0.048 0.05 1'

    retired={'iconTime','iconGear','dashScreen','iconScreen','iconArmPark','iconArmDecalsEmissive',
             'iconArmDecalsEmissiveMainJoystick','iconArmDecalsEmissiveSubJoystick'}
    assert not any(item.get('node') in retired for item in vehicle.iter('dashboard'))
    assert not any(l.get('node') in ('screenLight','screenLight1') for l in vehicle.iter('interiorLight'))
    assert not {'123','306','307','308','309','398','413'}.intersection(nodes)
    assert not any(n.get('name','').startswith(('ic_', 'FW_Ladehebel', 'subJoystick')) for n in nodes.values())
    lod,overlap,wiper_gap=interior(scene,nodes)
    audit,cover_gap=decals(scene,nodes)
    def vertices(name):
        return mesh(scene,next(i for i,e in nodes.items() if e.get('name')==name))[0]
    assert all(materials[i].find("CustomParameter[@name='colorScale']").get('value')=='0.08 0.08 0.08'
               for i in ('44','81'))
    assert '36' not in materials
    scale=vertices('Dachradio_dialPrint')
    assert scale and all(x>-.45 and 2.828<y<2.917 for x,y,z in scale)
    _,arm=mesh(scene,'327')
    assert len(arm)==48
    assert nodes['327'].find("TransformGroup[@name='FW_Bremspedal']") is not None
    assert nodes['328'] in nodes['327']
    for name,x0,z0 in [('Fussplatte',.150422,.501075),('Bremspedal',-.150422,.437325)]:
        face=vertices(name+'_silver')
        pad=face+vertices(name+'_steel')+vertices(name+'_rubber')
        assert all(abs(x-x0)<.060 and abs(z-z0)<.041 and 1.58<y<1.65 for x,y,z in pad)
        assert sum(abs(x-x0)<.02 and abs(y-1.624185)<.006 and abs(z-z0)<.007
                   for x,y,z in face)>30, name
    studs=vertices('Einstieg_silver')
    for sign in (-1,1):
        assert len([p for p in studs if sign*p[0]>.70 and p[2]>.14])>30
    cushions=vertices('Beifahrersitz_seatInset')
    assert all(.30<x<.80 and 1.70<y<2.23 and -.62<z<-.04 for x,y,z in cushions)
    assert all(any(e.get('name')=='Beifahrersitz_'+material for e in nodes.values())
               for material in ('seatHide','seatInset','seatSeam'))
    channels=lighting(vehicle,model,scene)
    grip=vertices('Handrad_rubber')
    size=max(v[0] for v in grip)-min(v[0] for v in grip)
    badge=vertices('Handrad_silver')
    width=max(v[0] for v in badge)-min(v[0] for v in badge)
    assert .399<size<.401 and .025<width<.046
    hand=tuple(map(float,nodes['148'].get('translation').split()))
    assert .17<math.hypot(hand[0],hand[2])<.20
    # Every pivot must be located in front of the dial and below its cover.
    needles={}
    for key,(x,y,z,length,*_) in GAUGES.items():
        vs=vertices('Zeiger'+key+('_ochre' if key=='RPM' else '_pointer'))
        pivot=point(x,y,z)
        distances=[math.dist(v,pivot) for v in vs]
        assert abs(max(distances)-length)<.0001, (key,distances)
        depths=[S*(b-pivot[1])-C*(c-pivot[2])+z for a,b,c in vs]
        assert min(depths)>.011 and max(depths)<.0248, key
        needles[key]=round(1000*max(distances),2)
    # Project the six new meshes into their 24 x 21 mm indicator windows.
    modes=['turnLightLeft','turnLightRight','lightState','lightState','turnLightHazard',None]
    for k,(_,ref,rgb) in enumerate(SIGNALS):
        shape=refs[ref]
        i=shape.get('nodeId')
        assert shape.get('name')=='Meldeleuchten_'+ref
        mat=materials[shape.get('materialIds')]
        assert mat.get('customShaderVariation')=='staticLight' and mat.find('Texture').get('fileId')=='11'
        assert mat.find("CustomParameter[@name='emitColor']").get('value')==rgb+' 1'
        signal,=vehicle.findall(f".//dashboard[@node='{ref}']")
        assert signal.get('displayType')=='EMITTER' and signal.get('valueType')==modes[k]
        assert signal.get('lightTypes')=={2:'0',3:'3'}.get(k)
        if k==5:
            assert signal.get('groups')=='MOTOR_STARTING'
        vs,faces=mesh(scene,i)
        for a,b,c in faces:
            ax,ay=a[0]-b[0],C*(a[1]-b[1])+S*(a[2]-b[2])
            cx,cy=c[0]-b[0],C*(c[1]-b[1])+S*(c[2]-b[2])
            assert ax*cy-ay*cx>0, (ref,a,b,c)
        u,v,w=point(*lamp_position(k),0)
        for x,y,z in vs:
            assert abs(x-u)<.012 and abs(C*(y-v)+S*(z-w))<.0105, i
            assert .0055<S*(y-v)-C*(z-w)<.008, i
    return dict(sha256=hashlib.sha256(package.read_bytes()).hexdigest(), version=desc.findtext('version'),
                decals=audit,cover_gap_mm=cover_gap,wiper_marking_gap_mm=wiper_gap,hub_overlap_mm=overlap,
                hood_mm2=hood_badges(scene,model),
                wheel_mm=round(size*1000,1), badge_mm=round(width*1000,1),
                needle_lengths_mm=needles, telltales=[ref for _,ref,_ in SIGNALS], interior_triangles=lod, lights=channels)


if __name__=='__main__':
    os.environ.setdefault('FW',str(Path(__file__).resolve().parents[2]/'target/release/feldwerk'))
    source, package, output = map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as work:
        result=verify(source,package,Path(work)/SCENE)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(result)
