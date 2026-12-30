"""Use the finished Feldwerk scene as the source for the shop illustration."""
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import os
import subprocess
import sys
from engines import NUMBERS
from paint import PRESETS

def preview(folder,fw,blender,data):
    directory=Path('obj')
    directory.mkdir()
    scene=folder/'r3dTrac.i3d'
    root=ET.parse(scene)
    materials={e.get('materialId'):e.get('name').removesuffix('_dry') for e in root.find('Materials')}
    materials.update({e.get('materialId'):'fw_glass' for e in root.find('Materials')
                      if e.get('name') in ('r3dWipeFront','r3dWipeHeck')})
    visual=json.loads(Path('fahrzeug.json').read_text())['appearance']['nodes']
    # Export all four sets of digits, including their raised edges. Ask
    # Feldwerk which meshes and materials are visible for each combination.
    variants=[]
    badges=set()
    for finish in range(1,len(PRESETS)+1):
        selected={}
        for motor,number in enumerate(NUMBERS,1):
            option=fw('vehicle',folder/'r3dTrac.xml','--appearance','--nodes',
                      '--option',f'design4={finish}','--option',f'motor={motor}')['appearance']
            paint_nodes=set(map(str,option['groups']['design4']['nodes']))
            for shape in root.find('Scene').iter('Shape'):
                i=shape.get('nodeId')
                if i not in paint_nodes or not option['nodes'][i]['visible']:
                    continue
                key=shape.get('shapeId')
                if shape.get('name').startswith('Typ'):
                    assert shape.get('name').startswith('Typ'+number+'_')
                    if finish==1:
                        badges.add(i)
                colour=materials[shape.get('materialIds')]
                if key in selected:
                    assert selected[key]==colour
                selected[key]=colour
        variants.append(selected)
    assert len(badges)==4
    assert len(variants[0])>10 and all(v.keys()==variants[0].keys() for v in variants)
    paint={}
    meshes={}
    # Feldwerk reports the switch on the parent. Do not flatten hidden
    # ballast groups into the base tractor's store and mod thumbnails.
    hidden_ballast={shape.get('nodeId') for group in root.find('Scene').iter('TransformGroup')
                    if group.get('name','').startswith('FW_Ballast')
                    and not visual[group.get('nodeId')]['visible'] for shape in group.iter('Shape')}
    assert len(hidden_ballast)==24
    for e in root.find('Scene').iter('Shape'):
        i=e.get('nodeId')
        if i in hidden_ballast:
            continue
        if e.get('name','').startswith('r3dGlow') or e.get('name')=='Kontrolle_cabDipped':
            fw('obj-export',scene,i,directory/(i+'.obj'))
            continue
        if e.get('name')=='Kontrolle_cabBeam':
            continue
        if e.get('name') in ('Leuchten_litTop','Leuchten_litAux','Leuchten_litTail','Leuchten_litBrake','Leuchten_litTurnLeft','Leuchten_litTurnRight'):
            fw('obj-export',scene,i,directory/(i+'.obj'))
            meshes[i]=[e.get('name'),[materials[e.get('materialIds')]]]
            continue
        if e.get('nonRenderable')=='true' or e.get('skinBindNodeIds') or '_lit' in e.get('name',''):
            continue
        # A visible default badge would duplicate the switchable copy in Blender.
        if e.get('name','').startswith('Typ') and '_letter' in e.get('name') and i not in badges:
            continue
        if i not in badges and not visual.get(i,{}).get('visible',True):
            continue
        if int(i) in (194,201,483,250,253,256,259,262):
            continue
        if e.get('name','').startswith('Blitzersockel') or 134<=int(i)<=139 or 462<=int(i)<=466:
            continue
        names=[materials[m] for m in e.get('materialIds').split(',')]
        if all('decal' in n.lower() for n in names):
            continue
        fw('obj-export',scene,i,directory/(i+'.obj'))
        meshes[i]=[e.get('name'),names]
        if e.get('shapeId') in variants[0]:
            paint[e.get('name')]=[v[e.get('shapeId')] for v in variants]
    for key,path,node in [('tire','tires/trelleborg/TM800/540_65R34',3),('outer','rims/rim001',4),
                          ('inner','rims/rim001',9),('hub','hubs/hubs',47)]:
        fw('obj-export',data/'shared/wheels'/(path+'.i3d'),node,directory/(key+'.obj'))
    Path('meshes.json').write_text(json.dumps(meshes))
    Path('paint.json').write_text(json.dumps(paint,indent=2))
    blender('render.py')
    if os.getenv('PROOF'):
        return
    blender('motorbild.py')
    subprocess.run([os.environ.get('PIL_PYTHON',sys.executable),Path(__file__).resolve(),'dds',folder],check=True)

if __name__=='__main__' and sys.argv[1]=='dds':
    from PIL import Image
    for name,codec in [('store','DXT5'),('icon','DXT1')]:
        with Image.open(name+'.png') as image:
            assert image.size==(512,512)
            image.save(Path(sys.argv[2])/('store_R3DTrac.dds' if name=='store' else 'mod_R3DTrac.dds'),pixel_format=codec)
