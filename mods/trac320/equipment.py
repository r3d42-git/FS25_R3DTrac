"""Fixed equipment, plate and individually switched lamps in the assembled vehicle."""
from xml.etree import ElementTree as ET
from copy import deepcopy

REMOVED = ('frontloader', 'design3', 'design5', 'design6', 'design7', 'design8', 'design9', 'designColor4')
POSITIONS = {
    143:'-0.985 2.328 0.968', # right upper lamp, 4 mm forward of the bracket
    432:'-0.278327 -0.058 0.578512', 435:'-0.188327 -0.058 0.578512',
    # Give the rear plate and its pair of lamps clearance above the nameplate.
    144:'0 3.074 -0.903',
    545:'0 3.076 0.335', # optional crop sensor, between hatch and GPS
}
# Shader-free overlays are independently switched even if the light quality
# setting disables dynamic spotlights. Brake and tail have disjoint faces.
CHANNELS = {
    'litWorkFront':('defaultLight','2','4 3.8 3.5 1'),
    'litWorkRear':('defaultLight','1','4 3.8 3.5 1'),
    'litTop':('defaultLight','0 3','4 3.8 3.4 1'),
    'litAux':('defaultLight','3','4 3.9 3.6 1'),
    'litTail':('defaultLight','0','1.15 0.008 0.005 1'),
    'litBrake':('brakeLight',None,'4 0.03 0.01 1'),
    'litTurnLeft':('turnLightLeft',None,None),
    'litTurnRight':('turnLightRight',None,None),
}


def indicator_material(mat):
    # The staticLight_vertex shader takes emission RGB from the exported
    # vertex colour. Slot 1 is driven by Lights and shares its clock.
    mat.attrib.pop('diffuseColor',None)
    mat.attrib.update(customShaderId='14',customShaderVariation='staticLight_vertex')
    for key,value in [('colorScale','0.78 0.19 0.008'),('lightIds0','0 0 0 0'),
                      ('lightTypeBitMask','1'),('blinkSimple','1 0')]:
        ET.SubElement(mat,'CustomParameter',name=key,value=value)
    for name,file_id in [('detailDiffuse','26'),('detailNormal','19'),('detailSpecular','75')]:
        ET.SubElement(mat,'Custommap',name=name,fileId=file_id)
    for tag,file_id in [('Texture','11'),('Normalmap','8'),('Glossmap','3')]:
        ET.SubElement(mat,tag,fileId=file_id)


def indicator_spots(root, model):
    # The two light profiles require independent nodes. Sharing one node
    # would let the inactive profile hide the spot in the active one.
    low=model.find(".//TransformGroup[@nodeId='93']")
    next_id=max(int(n.get('nodeId','0')) for n in model.find('Scene').iter())+1
    for i,(side,end,angle) in enumerate([('Left','Front','-156 16 0'),
                                         ('Right','Front','-156 -16 0'),
                                         ('Right','Back','-24 16 0'),
                                         ('Left','Back','-24 -16 0')]):
        tag='turnLight'+side
        original=tag+end
        spot=model.find(f".//Light[@name='{original}']")
        spot.attrib.update(rotation=angle,color='1 0.29 0.012',range='5.5',
                           coneAngle='125',dropOff='2')
        low_spot=deepcopy(spot)
        name='r3d'+side+end+'Low'
        low_spot.attrib.update(nodeId=str(next_id+i),name=name)
        ET.SubElement(root.find('i3dMappings'),'i3dMapping',id=name,node=f'0>0|2|2|0|{len(low)}')
        low.append(low_spot)
        ET.SubElement(root.find('lights/realLights/low'),tag,node=name)


def fit(root,model):
    root.find("licensePlates/licensePlate[@position='FRONT']").set('placementArea','0.18 0.26 0.10 0.26')
    root.find("enterable/cameras/camera[@node='outdoorCamera']").set('useMirror','true')
    # The opaque insert has a metallic finish but no reflection camera of
    # its own. Leave the working mirror shader and its priority untouched.
    model.find("Materials/Material[@name='fw_backing']").set('specularColor','0.16 1 1')
    for key in ('rubyGlass','amberGlass','rubyFlash','amberFlash'):
        mat=model.find(f"Materials/Material[@name='fw_{key}']")
        if key.endswith('Glass'):
            mat.set('alphaBlending','true')
            mat.set('specularColor','0.15 1 0')
        else:
            mat.set('specularColor','0.28 1 0.6')
    chassis=model.find('Scene')[0][0]
    for key in ('opticGlass','opticChrome','opticBright','opticShade'):
        mat=model.find(f"Materials/Material[@name='fw_{key}']")
        mat.set('specularColor','0.9 0.9 0.9')
        if key=='opticGlass':
            mat.set('alphaBlending','true')
    lights=root.find('lights')
    controls={'defaultLight':lights.find('defaultLights'),
              'brakeLight':ET.SubElement(lights,'brakeLights')}
    indicator_spots(root,model)
    turn=ET.SubElement(lights,'turnLights')
    controls.update(turnLightLeft=turn,turnLightRight=turn)
    group=next(i for i,e in enumerate(chassis) if e.get('name')=='FW_Leuchten')
    for key,(tag,types,emit) in CHANNELS.items():
        name='r3d'+key[3:]
        index=next(i for i,e in enumerate(chassis[group]) if e.get('name')=='Leuchten_'+key)
        shape=chassis[group][index]
        shape.set('visibility','true' if tag.startswith('turnLight') else 'false')
        shape.set('castsShadows','false')
        mat=model.find(f"Materials/Material[@materialId='{shape.get('materialIds')}']")
        assert mat.get('name')=='fw_'+key
        ET.SubElement(root.find('i3dMappings'),'i3dMapping',id=name,node=f'0>0|{group}|{index}')
        if tag.startswith('turnLight'):
            indicator_material(mat)
            ET.SubElement(controls[tag],tag,node=name,uvSlotIndex='1',intensity='6')
        else:
            mat.set('emissiveColor',emit)
            switch=ET.SubElement(controls[tag],tag,node=name,toggleVisibility='true')
            if types:
                switch.set('lightTypes',types)
