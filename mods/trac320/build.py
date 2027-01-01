"""Build the LS25 R3D-trac directly from the GIANTS LS22 4220 and OM366 prefab."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import giants_vehicle, flashers, sound, equipment, halogen, instruments, cab_controls
import dashlight, engines, ballast_config, wipers, weather, wipe, drive, trac_controls, simplify
import json
import os
import subprocess
import sys
import paint, identity, giants_scene, giants_mesh, giants_materials, giants_lights

HERE=Path(__file__).resolve().parent
FW=Path(os.environ['FW']).resolve()
BLENDER=os.environ.get('BLENDER','/Applications/Blender.app/Contents/MacOS/Blender')
DATA=Path(os.environ['FELDWERK_DATA'])
MOD=paint.PACKAGE
SCENE=identity.SCENE
XML=identity.VEHICLE

def fw(*args):
    return json.loads(subprocess.check_output([FW,*map(str,args)]))

def write(path, data):
    Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    return path

def blender(name):
    subprocess.run([BLENDER,'-b','--factory-startup','-t','8','--python-exit-code','1',
                    '--python',HERE/name],check=True)

def positions(path):
    return [tuple(map(float,l.split()[1:])) for l in Path(path).read_text().splitlines() if l.startswith('v ')]

def assemble(folder,ls22):
    scene=folder/SCENE
    model=giants_scene.create(ls22,giants_lights.scene)
    path=folder/'tractor.i3d.shapes'
    mats=giants_mesh.build(ls22/'fastrac4220.i3d',path,fw,model)
    model.find('Shapes').set('externalShapesFile',path.name)
    giants_materials.install(model,ls22,folder)
    for n in model.iter('Shape'):
        n.set('materialIds',','.join(map(str,mats[int(n.get('shapeId'))])))
    ET.indent(model)
    model.write(scene,encoding='utf-8',xml_declaration=True)
    fw('obj-export','split.i3d',338,'body.obj')
    blender('body.py')
    merged=folder/'merged.i3d'
    imported=fw('i3d-import',scene,'Aufbau.i3d',merged,'--parent',2)
    write('import.json',imported)
    ids=imported['node_ids']
    anchors=json.loads(Path('anchors.json').read_text())
    actions=[dict(op='objects',action='move',ids=[ids[i]],parent=target,keep_world=True)
             for i,target in anchors.items()]
    final=folder/'joined.i3d'
    fw('apply',merged,write('montage.json',actions),final)
    # Compare world-space geometry after attaching moving subtrees.
    report={}
    for group in ET.parse('Aufbau.i3d').find('Scene'):
        if group.get('nodeId') not in anchors:
            continue
        node=ids[group[0].get('nodeId')]
        for file,label in [(merged,'before'),(final,'after')]:
            fw('obj-export',file,node,f'{node}-{label}.obj')
        a,b=[positions(f'{node}-{label}.obj') for label in ('before','after')]
        error=max(abs(x-y) for v,w in zip(a,b) for x,y in zip(v,w))
        if error>.00002 or len(a)!=len(b):
            raise ValueError(f'Position {node}: {error}')
        report[group.get('name')]=dict(vertices=len(a),max_component_error_m=error)
    write('positionen.json',report)
    merged.unlink()
    path.unlink()
    final.replace(scene)

def verify_source(ls22):
    from hashlib import sha256
    result={}
    for line in (HERE/'ls22.sha256').read_text().splitlines():
        expected,name=line.split()
        if sha256((ls22/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Abweichende LS22-Quelldatei: {name}')
        result[name]=expected
    return result


def descriptor(folder):
    desc=ET.Element('modDesc',descVersion='105')
    ET.SubElement(desc,'author').text='R3D42'
    ET.SubElement(desc,'version').text=identity.VERSION
    def languages(elem,de,en):
        ET.SubElement(elem,'en').text=en
        ET.SubElement(elem,'de').text=de
    languages(ET.SubElement(desc,'title'),paint.NAME,paint.NAME)
    # Reuse the packaged description including the CDATA line breaks.
    desc.append(ET.Comment("description"))
    ET.SubElement(desc,'iconFilename').text=identity.BADGE
    ET.SubElement(desc,'multiplayer',supported='false')
    (folder/identity.BRAND_ICON).write_bytes((HERE.parents[1]/'mod'/identity.BRAND_ICON).read_bytes())
    ET.SubElement(ET.SubElement(desc,'brands'),'brand',name='TRIORD',title='TRIORD',image=identity.BRAND_ICON)
    ET.SubElement(ET.SubElement(desc,'storeItems'),'storeItem',xmlFilename=XML)
    texts=ET.SubElement(desc,'l10n')
    for key,de,en in [*giants_lights.TEXTS,('fwPaint','Lackierung','Paint scheme'),
                      *ballast_config.TEXTS, *[row[:3] for row in paint.PRESETS]]:
        languages(ET.SubElement(texts,'text',name=key),de,en)
    wipe.register(desc)
    drive.register(desc)
    ET.indent(desc)
    from xml.dom.minidom import parse
    with parse(str(HERE.parents[1]/'mod/modDesc.xml')) as document:
        description, = document.getElementsByTagName('description')
        xml = ET.tostring(desc, encoding='utf-8', xml_declaration=True)
        (folder/'modDesc.xml').write_bytes(xml.replace(b'<!--description-->', description.toxml(encoding='utf-8')))


def controls(root):
    blades=ET.SubElement(root,'wipers')
    for side,intervals in [('Front',[('0.75','2.0'),('0.75','0.0'),('1.10','0.0')]),('Back',[('1.0','2.0')])]:
        blade=ET.SubElement(blades,'wiper',animName=f'wiper{side}Animation')
        for speed,pause in intervals:
            ET.SubElement(blade,'state',animSpeed=speed,animPause=pause)
    dashboard=ET.SubElement(root,'dashboard')
    groups=ET.SubElement(dashboard,'groups')
    ET.SubElement(groups,'group',name='MOTOR_STARTING',isMotorStarting='true')
    ET.SubElement(groups,'group',name='MOTOR_ACTIVE',isMotorStarting='true',isMotorRunning='true')
    ET.SubElement(groups,'group',name='MOTOR_POST',isMotorStarting='false',isMotorRunning='true')
    default=ET.SubElement(dashboard,'default')
    ET.SubElement(default,'dashboard',displayType='EMITTER',node='r3dSteeringScale',
                  idleValue='0',intensity='0.1',groups='MOTOR_ACTIVE')
    ET.SubElement(default,'dashboard',displayType='EMITTER',node='r3dSignalPark',
                  idleValue='-1',emitColor='RED',groups='MOTOR_STARTING')


def bind(root,scene):
    mappings=root.find('i3dMappings')
    bound={entry.get('id') for entry in mappings}
    wanted={v for el in root if el is not mappings for n in el.iter() for a in n.attrib.values() for v in a.split()}
    paths={i:path for path,i in simplify.paths(scene)}
    for node in scene.iter():
        key=node.get('name')
        # The trailer meshes share their parent attachment names.
        if key in ('trailerAttacherNode', 'trailerLowNode') and node.tag == 'Shape':
            continue
        if key in wanted and key not in bound:
            ET.SubElement(mappings,'i3dMapping',id=key,node=paths[node.get('nodeId')])
            bound.add(key)


def vehicle(folder,ls22,prefab):
    schema='{http://www.w3.org/2001/XMLSchema-instance}noNamespaceSchemaLocation'
    root=ET.Element('vehicle',{'type':'tractor',schema:'https://validation.gdn.giants-software.com/xml/fs25/vehicle.xsd'})
    ET.SubElement(root,'annotation').text=f'R3D-trac | R3D42, GIANTS Software (LS22). OM366: {sound.AUTHOR}.'
    shop=ET.SubElement(root,'storeData')
    ET.SubElement(shop,'name').text=paint.NAME
    specs=ET.SubElement(shop,'specs')
    ET.SubElement(specs,'power').text='235'
    ET.SubElement(specs,'maxSpeed').text='65'
    ET.SubElement(ET.SubElement(shop,'functions'),'function').text='$l10n_function_tractor'
    for k,v in dict(image=identity.SHOP,price='118500',lifetime='600',rotation='0',brand='TRIORD',
                    category='tractorsM',shopTranslationOffset='0 -0.098 0',shopRotationOffset='-0.065 0 0').items():
        ET.SubElement(shop,k).text=v
    giants_vehicle.create(ls22,root)
    sound.prepare(folder,root,prefab)
    rims=ET.SubElement(root,'rimColorConfigurations',useDefaultColors='true')
    for name in ('SHARED_YELLOW2','chrome'):
        ET.SubElement(rims,'rimColorConfiguration',materialTemplateName=name)
    giants_lights.create(root)
    controls(root)
    ET.SubElement(root,'i3dMappings')
    model=ET.parse(folder/SCENE)
    flashers.install(model.find('Scene'),folder)
    model.write(folder/SCENE,encoding='utf-8',xml_declaration=True)
    paint.add_options(root,folder/SCENE)
    model=ET.parse(folder/SCENE)
    chassis=model.find('Scene')[0][0]
    lamps=next(i for i,e in enumerate(chassis) if e.get('name')=='FW_Fahrlicht')
    lens=next(i for i,e in enumerate(chassis[lamps]) if e.get('name')=='Fahrlicht_litLens')
    face=chassis[lamps][lens]
    face.set('visibility','false')
    face.set('castsShadows','false')
    mat=model.find("Materials/Material[@materialId='"+face.get('materialIds')+"']")
    mat.set('emissiveColor','4 3.8 3.4 1')
    ET.SubElement(root.find('i3dMappings'),'i3dMapping',id='r3dLowLamps',node=f'0>0|{lamps}|{lens}')
    lights=ET.SubElement(root.find('lights'),'defaultLights')
    ET.SubElement(lights,'defaultLight',node='r3dLowLamps',lightTypes='0 3',toggleVisibility='true',
                  isBottomLight='true')
    # Keep the lower lenses and dipped beams on when using the front linkage.
    root.find("attacherJoints/attacherJoint[@node='attacherJointFront']").set('useTopLights','false')
    equipment.fit(root,model)
    halogen.install(model,folder)
    instruments.fit(root,model)
    cab_controls.fit(root,model)
    dashlight.fit(root,model)
    engines.badges(root,model)
    ballast_config.fit(root,model)
    wipers.fit(root,model)
    weather.fit(model,folder,blender)
    wipe.install(folder,root,model)
    drive.install(folder)
    trac_controls.fit(root,model)
    simplify.strip_resources(model,folder)
    bind(root,model.find('Scene'))
    order="""annotation storeData base wheels design10Configurations design4Configurations rimColorConfigurations
             designConfigurations design2Configurations crabSteering lights speedRotatingParts attacherJoints
             powerTakeOffs connectionHoses enterable motorized drivable licensePlates animations cylindered
             wipers suspensions fillUnit dashboard ai foliageBending cropSensor wearable washable i3dMappings""".split()
    root[:]=sorted(root,key=lambda e:order.index(e.tag))
    ET.indent(model)
    model.write(folder/SCENE,encoding='utf-8',xml_declaration=True)
    ET.indent(root)
    ET.ElementTree(root).write(folder/XML,encoding='utf-8',xml_declaration=True)
    descriptor(folder)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ls22',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--prefab',type=Path,required=True)
    parser.add_argument('--geometry',action='store_true')
    args=parser.parse_args()
    ls22=args.ls22.resolve()
    prefab=args.prefab.resolve()
    inputs=verify_source(ls22)
    sound.prefab_files(prefab)
    args.out.mkdir(parents=True,exist_ok=False)
    os.chdir(args.out)
    write('Quellen.json',dict(LS22=inputs,OM366=sound.PREFAB_SHA,version=identity.VERSION))
    folder=Path(MOD)
    folder.mkdir()
    assemble(folder,ls22)
    vehicle(folder,ls22,prefab)
    write('fahrzeug.json',fw('vehicle',MOD+'/'+XML,'--nodes','--appearance','--option','motor=4','--steps',10))
    if args.geometry:
        return
    from preview import preview
    preview(Path(MOD),fw,blender,DATA)
    from clearance import check_wings
    write('freiraum.json',check_wings())
    write('fahrzeug.json',fw('vehicle',MOD+'/'+identity.VEHICLE,'--nodes','--appearance','--steps',10))
    target=MOD+'.zip'
    write('paket.json',fw('mod-pack',MOD,target))
    from check_sources import audit
    write('Herkunft.json',audit(Path('.'),prefab))
    write('ModCheck.json',fw('mod-check',target))
    write('Szene.json',fw('inspect',folder/SCENE))
    from hud_preview import preview as drive_preview
    drive_preview(target,'Antriebsanzeige.html')
    subprocess.run([sys.executable,HERE/'check.py',prefab,target,'Pruefung.json'],check=True)
    subprocess.run([sys.executable,HERE/'check_cockpit.py',ls22,target,'Cockpit.json'],check=True)
    for script,report in [('check_glass.py','Optik.json'),('check_equipment.py','Ausstattung.json'),
                          ('check_paint.py','Lackierung.json'),('check_weather.py','Wetter.json'),('check_wipers.py','Wischer.json'),
                          ('check_ballast.py','Gewichte.json')]:
        subprocess.run([sys.executable,HERE/script,target,report],check=True)

if __name__=='__main__':
    main()
