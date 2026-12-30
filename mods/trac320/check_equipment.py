"""Verify retained accessory combinations and fixed parts with Feldwerk."""
from itertools import product
from pathlib import Path
import json
import os
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import check
import equipment
from check_glass import mesh


def check_plate(package, scene, vehicle):
    front=vehicle.find("licensePlates/licensePlate[@position='FRONT']")
    assert front.get('node')=='licensePlateFront' and front.get('preferedType')=='SQUARISH'
    assert vehicle.find("licensePlates/licensePlate[@position='BACK']").get('node')=='licensePlateBack'
    anchor=scene.find(".//*[@name='licensePlateFront']")
    assert anchor.get('rotation','0 0 0')=='0 0 0'
    x,y,z=map(float,anchor.get('translation').split())
    with TemporaryDirectory() as work:
        path=Path(package.extract(check.SCENE,work))
        package.extract(ET.fromstring(package.read(check.SCENE)).find('Shapes').get('externalShapesFile'),work)
        def points(name):
            return mesh(path,scene.find(f".//Shape[@name='{name}']").get('nodeId'))[0]
        bracket=points('Kennzeichenhalter_black')
        housing=points('FluegelVR_wing')
        lamps=[p for p in points('Leuchten_litTop') if p[0]<0]
        assert min(p[0] for p in lamps)<x<max(p[0] for p in lamps)
        top=max(p[1] for p in housing)
        assert -.001 < min(p[1] for p in bracket)-top <= 0
        assert .003 < z-max(p[2] for p in bracket) < .005
        assert min(p[2] for p in bracket)>max(p[2] for p in points('Aussenspiegel_black'))
        assert max(p[1] for p in lamps+points('Leuchten_amberGlass'))<top
        # Standard map plate bodies, before the optional map-specific frame.
        up,right,down,left=map(float,front.get('placementArea').split())
        gaps={}
        for region,width,height in [('US',.300,.150),('EU',.255,.130),('AS',.335,.155)]:
            assert width/2<=min(left,right) and height/2<=min(up,down)
            gap=y-height/2-top
            assert gap>.028
            gaps[region]=round(gap*1000,1)
        return dict(node=[x,y,z],clearance_mm=gaps)


def validate(archive):
    with ZipFile(archive) as package:
        scene=ET.fromstring(package.read(check.SCENE)).find('Scene')
        vehicle=ET.fromstring(package.read(check.VEHICLE))
        plate=check_plate(package,scene,vehicle)
        profile=ET.fromstring(package.read('r3dStrobe.xml'))
        assert not any(e.get('linkNode') in ('horn1','horn2') for e in vehicle.iter())
        assert not any('beaconslb' in path.lower() for path in package.namelist())
        assert not any(name.startswith(('textures/beaconEmisive','textures/strobe_','textures/r3dLights_',
                                        'textures/jcbLights_')) for name in package.namelist())
        for path in (check.SCENE,check.VEHICLE,'modDesc.xml'):
            data=package.read(path).lower()
            assert all(key not in data for key in (b'lightbar', b'beaconslb', b'lichtleiste'))
        assert not {str(i) for i in range(10,40)}.intersection(s.get('shapeId') for s in scene.iter('Shape'))
    assert [option.get('name') for option in vehicle.find('designConfigurations')]==[
        '$l10n_configuration_'+key for key in ('nobeacon','Beacon1','Beacon2','Beacon3')]
    assert len(vehicle.find('design2Configurations'))==4
    lights=vehicle.find('lights/beaconLights')
    assert len(lights)==12
    assert vehicle.find('lights/staticLightCompounds') is None
    for suffix,number in (('','10'),('1','09'),('2','02')):
        for side in ('Left','Right'):
            beacon=lights.find(f"beaconLight[@node='beaconLight{side}{suffix}']")
            assert beacon.get('filename')==f'$data/shared/assets/beaconLights/lizard/beaconLight{number}.xml'
    # Test the shared light including its static glass, emitter and spot.
    data=Path(os.environ['FELDWERK_DATA'])
    path='shared/assets/beaconLights/lizard/beaconLight18.xml'
    prefab=ET.parse(data/path)
    variation=prefab.find("variations/variation[@name='BLINK']")
    assert variation.find('staticLight').get('multiBlink')=='true'
    assert variation.find('realLight') is not None
    assert prefab.findtext('filename')=='$data/'+path.replace('.xml','.i3d')
    asset=ET.parse((data/path).with_suffix('.i3d'))
    spot=asset.find(".//Light[@name='variationBlink_realLight']")
    assert spot.get('type')=='spot' and float(spot.get('range'))>0
    assert spot.get('rotation')=='30 0 0'
    # Validate the shared lens paths and compare against the original double pulse.
    assert profile.findtext('filename')==prefab.findtext('filename')
    assert profile.find('rootNode').get('node')=='0>'
    mode,=profile.find('variations')
    assert mode.get('name')=='BLINK' and mode.get('rootNode')=='0>0'
    shared=asset.find('Scene')[0][0]
    assert shared[0].get('name')=='variationBlink_static' and shared[1] is spot
    lens,=mode.findall('staticLight')
    assert lens.get('node')=='0>0|0' and lens.get('multiBlink')=='true'
    assert lens.get('multiBlinkParameters')==variation.find('staticLight').get('multiBlinkParameters')
    scale=lens.find('intensityScale')
    assert [float(scale.get(k)) for k in ('minDistance','minIntensity','maxDistance','maxIntensity')]==[3,18,25,25]
    assert float(lens.get('intensity'))==18
    assert mode.find('realLight').attrib==dict(node='0>0|1',useRealLight='false')
    pads=set()
    for i in range(1,7):
        key=f'beaconStrobe{i}'
        light,=lights.findall(f"beaconLight[@node='{key}']")
        assert light.get('filename')=='r3dStrobe.xml' and not len(light)
        assert light.get('realLight')==key+'Spot'
        mount=scene.find(f".//TransformGroup[@name='{key}']")
        assert mount.get('rotation')==('90 0 180' if i<=4 else '-90 0 0')
        pad,=mount.findall('Shape')
        road,=mount.findall('Light')
        assert road.get('name')==key+'Spot' and road.get('visibility')=='false'
        for attr in ('type','translation','rotation','coneAngle','dropOff'):
            assert road.get(attr)==spot.get(attr), attr
        assert abs(float(road.get('range'))/float(spot.get('range'))-.60)<1e-5
        for channel,original in zip(road.get('color').split(),spot.get('color').split(),strict=True):
            assert abs(float(channel)-.30*float(original))<1e-5
        assert pad.get('name')==f'Blitzersockel{i}' and pad.tag=='Shape'
        pads.add(pad.get('shapeId'))
    assert len(pads)==1
    base={n.get('nodeId'):n for n in scene.iter() if n.get('nodeId')}
    cases=[]
    for beacons,strobes in product(range(1,5),range(1,5)):
        requested={'design':beacons,'design2':strobes}
        options=[s for k,v in requested.items() for s in ('--option',f'{k}={v}')]
        data=check.feldwerk(os.environ['FW'],'vehicle',archive,check.VEHICLE,
                            '--appearance','--nodes','--steps','10',*options)
        assert not data['schema']['mapping_issues'] and not data['physics']['unresolved_references']
        app=data['appearance']
        assert not set(app['groups']).intersection(equipment.REMOVED)
        assert all(app['groups'][key]['index']==idx for key,idx in requested.items())
        ids={n['name']:n['id'] for n in data['nodes']}
        assert data['schema']['mappings']['licensePlateFront']==ids['licensePlateFront']
        # Feldwerk only reports nodes affected by options. Walk up the
        # hierarchy, consulting the I3D defaults for unchanged nodes.
        parents={n['id']:n.get('parent') for n in data['nodes']}
        def visible(name):
            current=ids[name]
            if base[str(current)].get('nonRenderable')=='true':
                return False
            while current:
                key=str(current)
                default=base[key].get('visibility','true')!='false'
                if not app['nodes'].get(key,{}).get('visible',default):
                    return False
                current=parents[current]
            return True
        for name in ('Kennzeichenhalter_black','Kennzeichenhalter_steel','Dachluke_ivory','GPS_ivory','Antenne_black','Heckschrift_white',
                     'Doppelscheinwerfer_black','Aussenspiegel_black','Aussenspiegel_backing','decalMirrorLeftBig','decalMirrorRightBig',
                     'decalMirrorInterior','Leuchten_opticGlass','Leuchten_rubyGlass','Leuchten_amberGlass'):
            assert visible(name),(requested,name)
        assert not {'markers','markerLightsAll','gps','extinguisher','horn1','horn2'}.intersection(ids)
        for idx,suffix in ((2,'1'),(3,''),(4,'2')):
            for side in ('Left','Right'):
                assert visible('beaconLight'+side+suffix)==(beacons==idx)
        for i in range(1,7):
            expected=(strobes in (3,4)) if i in (3,4) else (strobes in (2,4))
            key=f'beaconStrobe{i}'
            assert data['schema']['mappings'][key+'Spot']==ids[key+'Spot']
            assert parents[ids[key+'Spot']]==ids[key]
            assert visible('beaconStrobe'+str(i))==visible('Blitzersockel'+str(i))==expected
        cases.append(requested)
    return dict(sha256=check.digest(archive),cases=len(cases),selections=cases,front_plate=plate,
                strobes=dict(count=6,range_m=float(road.get('range')),rgb=road.get('color'),scale=scale.attrib))


if __name__=='__main__':
    result=validate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+'\n')
    print(result['cases'],'geprüfte Zubehörkombinationen')
