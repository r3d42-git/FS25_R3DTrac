"""Install the two instance-local rain materials and their animation listener."""
import copy
from math import radians
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET
import wipers

SHADER='r3dWipeShader.xml'
SCRIPT='R3DWipe.lua'
TYPE='r3dRainTractor'


def register(desc):
    specs=ET.SubElement(desc,'specializations')
    ET.SubElement(specs,'specialization',name='r3dWipe',className='R3DWipe',filename=SCRIPT)
    types=ET.SubElement(desc,'vehicleTypes')
    tractor=ET.SubElement(types,'type',name=TYPE,parent='tractor',className='Vehicle',
                          filename='$dataS/scripts/vehicles/Vehicle.lua')
    ET.SubElement(tractor,'specialization',name='r3dWipe')


def install(folder,vehicle,model):
    for filename in (SCRIPT,SHADER):
        shutil.copyfile(Path(__file__).with_name(filename),folder/filename)
    vehicle.set('type',TYPE)
    files=model.find('Files')
    shader=str(max(int(x.get('fileId')) for x in files)+1)
    ET.SubElement(files,'File',fileId=shader,filename=SHADER)
    materials=model.find('Materials')
    glass=materials.find("Material[@name='fw_glass']")
    for spec in (wipers.FRONT,wipers.BACK):
        target=model.find(f".//Shape[@name='{spec.name}scheibe_glass']")
        assert target.get('materialIds')==glass.get('materialId')
        mid=str(max(int(x.get('materialId')) for x in materials)+1)
        pane=ET.SubElement(materials,'Material',name='r3dWipe'+spec.name,materialId=mid,
                           alphaBlending='true',customShaderId=shader)
        geometry=(spec.height,spec.inner,spec.outer,radians(spec.angle))
        ET.SubElement(pane,'CustomParameter',name='wipeGeometry',value=' '.join(f'{v:.9g}' for v in geometry))
        for tag in ('Texture','Normalmap','Glossmap'):
            pane.append(copy.deepcopy(glass.find(tag)))
        target.set('materialIds',mid)
    ET.indent(model)
