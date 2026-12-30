"""Fit LS25 paint and window materials to the exterior of the R3D-trac."""
from ballast_config import STEPS
import copy
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
from xml.etree import ElementTree as ET

# Use separate projections for each area. The three orientations of each
# area have independent dirt, wear and exposure. The last row holds glass.
AREAS = (
    ('Rahmen', 'Tragrahmen', *(f'BallastV{kg}' for kg in STEPS)),
    ('Einstieg',),
    ('FluegelVL', 'FluegelVR', 'Kennzeichenhalter', 'Doppelscheinwerfer'),
    ('Heckfluegel',),
    ('Heckplattform', 'Trapez', *(f'BallastH{kg}' for kg in STEPS)),
    ('Motorhaube', 'Typ180', 'Typ210', 'Typ235', 'Typ320', 'Triquetta'),
    ('Kabine', 'Frontscheibe', 'TuerL', 'TuerR', 'Heckscheibe'),
    ('Dachluke', 'GPS', 'Antenne', 'Abgas', 'Ansaugung'),
    ('Frontwischer','Frontblatt','Heckwischer','Heckblatt','FrontAntrieb','HeckAntrieb'),
)
ZONE = {part: i for i,parts in enumerate(AREAS) for part in parts}
MASK = 'textures/r3dWeather_vmask'
WIDTH,HEIGHT = 2048,1024

def mask_dds(path):
    # Numerical linear RGB mask, not a colour image. BC1 plus a complete
    # filtered mip chain down to 1x1 (one block for the smallest levels).
    from PIL import Image
    image=Image.frombytes('RGB',(WIDTH,HEIGHT),Path('weather.rgb').read_bytes())
    write_bc1(image,path)

def write_bc1(image,path):
    from PIL import Image
    blobs=[]
    while True:
        stream=BytesIO()
        image.save(stream,format='DDS',pixel_format='DXT1')
        header=bytearray(stream.getvalue()[:128])
        assert header[84:88]==b'DXT1'
        if not blobs:
            main=header
        payload=stream.getvalue()[128:]
        assert len(payload)==8*((image.width+3)//4)*((image.height+3)//4)
        blobs.append(payload)
        if image.size==(1,1):
            break
        image=image.resize(tuple(max(1,v//2) for v in image.size),Image.Resampling.BOX)
    for offset,value in [(8,0xA1007),(20,len(blobs[0])),(28,len(blobs)),(108,0x401008)]:
        struct.pack_into('<I',main,offset,value)
    path.write_bytes(main+b''.join(blobs))

def streams(command, path, ids, cwd=None):
    subprocess.run(['cargo','run','--quiet','--offline','--locked','--manifest-path',
                    Path(__file__).with_name('Cargo.toml'),'--','weather-'+command,path,
                    *sorted(ids,key=int)],check=True,cwd=cwd)

def fit(model, folder, blender):
    files=model.find('Files')
    mats=model.find('Materials')
    by_id={m.get('materialId'):m for m in mats}
    shapes={}
    wet=set()
    dry=[]
    for group in model.find('Scene').iter('TransformGroup'):
        if not group.get('name','').startswith('FW_'):
            continue
        part=group.get('name')[3:]
        for obj in group.findall('Shape'):
            mid=obj.get('materialIds')
            if part not in ZONE:
                dry.append(obj)
                continue
            assert by_id[mid].get('name').startswith('fw_')
            wet.add(mid)
            key=obj.get('shapeId')
            region='glass' if by_id[mid].get('name')=='fw_glass' else ZONE[part]
            assert shapes.setdefault(key,region)==region
    assert set(shapes.values())==set(range(len(AREAS)))|{'glass'}
    # Shared plain colours in the cab and the lights must not pick up dirt.
    copies={}
    for obj in dry:
        mid=obj.get('materialIds')
        if mid in wet:
            if mid not in copies:
                clone=copy.deepcopy(by_id[mid])
                copies[mid]=str(max(map(int,by_id))+len(copies)+1)
                clone.set('materialId',copies[mid])
                clone.set('name',clone.get('name')+'_dry')
                mats.append(clone)
            obj.set('materialIds',copies[mid])
    path=folder/model.find('Shapes').get('externalShapesFile')
    streams('read',path,shapes)
    Path('weather-shapes.json').write_text(json.dumps(shapes))
    blender('weather_atlas.py')
    mask_dds(folder/(MASK+'.dds'))
    streams('install',path,shapes)

    mask_id=str(1+max(int(f.get('fileId')) for f in files))
    ET.SubElement(files,'File',fileId=mask_id,filename=MASK+'.png')
    assert files.find("File[@fileId='14']").get('filename')=='$data/shaders/vehicleShader.xml'
    for mid in sorted(wet,key=int):
        m=by_id[mid]
        name=m.get('name')[3:]
        assert m.get('customShaderId') is None and not len(m)
        m.set('customShaderId','14')
        if name=='glass':
            # Start with the game's own window transmission and microstructure.
            donor=by_id['75']
            assert donor.get('name')=='window_glassWindow_mat'
            m.attrib.pop('diffuseColor')
            m.extend(copy.deepcopy(list(donor)))
            m.find('Glossmap').set('fileId',mask_id)
            continue
        # The shader reads colour from colorScale. Do not additionally tint
        # the material using the generic diffuse/specular multipliers.
        rgb=m.attrib.pop('diffuseColor').split()[:3]
        m.attrib.pop('specularColor',None)
        params={'colorScale':' '.join(rgb)}
        if name in ('rubber','black','grey'):
            maps=(18,19,20)
            params['smoothnessScale']='0.42' if name=='rubber' else '0.72'
        else:
            assert name in ('lime','pine','thistle','jet','graphite','forest','ivory','red','silver','steel',
                            'tracRed','cream','municipal','blue'),name
            metallic=name in ('thistle','silver','steel')
            maps=(15,16,17) if metallic else (23,24,25)
            params.update(clearCoatIntensity='0.5',clearCoatSmoothness='0.85',smoothnessScale='0.90')
        for k,v in params.items():
            ET.SubElement(m,'CustomParameter',name=k,value=v)
        for k,i in zip(('detailDiffuse','detailNormal','detailSpecular'),maps):
            ET.SubElement(m,'Custommap',name=k,fileId=str(i))
        for tag,i in [('Texture','11'),('Normalmap','8'),('Glossmap',mask_id)]:
            ET.SubElement(m,tag,fileId=i)
    ET.indent(model)
