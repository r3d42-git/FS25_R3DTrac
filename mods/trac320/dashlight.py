"""Warm switched dial illumination and a second bank of icons above the steering column."""
from xml.etree import ElementTree as ET
from math import cos,sin,pi
from instruments import point, S, C, GAUGES,vec
from equipment import indicator_material
from cab_controls import DRIVE_SWITCHES

# Keep the instrument faces, digits and pointer pivots alive at all times.
NIGHT={'Instrumente_dialPrint':'1.38 .80 .285 1','Instrumente_greenBand':'.05 .61 .12 1',
       'Instrumente_warn':'.82 .024 .006 1','Seitenpult_dialPrint':'.64 .35 .11 1',
       'Dachradio_readout':'.043 .015 .003 1','Dachradio_dialPrint':'.68 .37 .115 1',
       'Dachradio_ochre':'1.03 .21 .018 1','Dachradio_ivory':'.42 .225 .072 1'}
NIGHT['Holmschalter_dialPrint']=NIGHT['Dachradio_dialPrint']
for key in GAUGES:
    NIGHT['Zeiger'+key+('_ochre' if key=='RPM' else '_pointer')]=('1.5 .35 .03 1' if key=='RPM' else '1.46 .97 .46 1')

ARROWS={'cabLeft':'Left','cabRight':'Right'}
LAMPS={'cabDipped':('0','.066 1.28 .149 1'),'cabBeam':('3','.052 .31 1.86 1')}
DRIVE_LAMPS={'r3dDrive4WD':'.066 1.28 .149 1',
             'r3dDriveFront':'1.38 .94 .055 1','r3dDriveRear':'1.38 .94 .055 1'}
RETIRED={'iconTime','iconGear','dashScreen','iconScreen','iconArmPark','iconArmDecalsEmissive',
         'iconArmDecalsEmissiveMainJoystick','iconArmDecalsEmissiveSubJoystick'}


def build(g):
    from geometry import COLORS
    COLORS.update(cabLeft=(.018,.16,.036),cabRight=(.018,.16,.036),
                  cabDipped=(.04,.98,.11),cabBeam=(.055,.23,.96))
    g.part('Kontrolle')
    for side in (-1,1):
        cx=side*.023
        for cy in (.118,.087):
            for r,d1,d2,mat in [(.014,.003,.005,'gaugeRing'),(.0129,.005,.006,'black'),
                               (.0119,.006,.007,'readout')]:
                g.rod(mat,point(cx,cy,d1),point(cx,cy,d2),r,36)

        def symbol(mat,coords,sign=1,depth=.0075):
            pts=[point(cx+sign*u*.001,cy+v*.001,depth) for u,v in coords]
            g.face(mat,pts if sign>0 else pts[::-1])

        cy=.118
        for shape in [[(-9,-1.7),(1,-1.7),(1,1.7),(-9,1.7)],[(.5,-6.8),(9,0),(.5,6.8)]]:
            symbol('cabLeft' if side<0 else 'cabRight',shape,side)
        cy=.087
        # A half-ellipse and three rays, angled down on dipped beam.
        for mat,depth in [('grey',.0074),('cabDipped' if side<0 else 'cabBeam',.0077)]:
            for j in range(12):
                a,b=[pi*(k/12-.5) for k in (j,j+1)]
                symbol(mat,[(1+r*cos(t),r*sin(t)) for r,t in ((5,a),(6.6,a),(6.6,b),(5,b))],depth=depth)
            symbol(mat,[(-.4,-6.6),(1.2,-6.6),(1.2,6.6),(-.4,6.6)],depth=depth)
            for y in (-4,0,4):
                z=y-(2.5 if side<0 else 0)
                symbol(mat,[(-8.6,z-.8),(-2,y-.8),(-2,y+.8),(-8.6,z+.8)],depth=depth)


def fit(root,model):
    scene=model.find('Scene')
    mats=model.find('Materials')
    ids=max(int(n.get('nodeId','0')) for n in scene.iter())
    mid=max(int(m.get('materialId','0')) for m in mats)
    mappings=root.find('i3dMappings')
    switches=root.find('lights/defaultLights')
    turn=root.find('lights/turnLights')
    def connect(name,path):
        ET.SubElement(mappings,'i3dMapping',id=name,node='0>'+'|'.join(map(str,path)))
    def emitter(shape,name,rgb):
        nonlocal mid
        mid+=1
        ET.SubElement(mats,'Material',materialId=str(mid),name='fw_'+name,
                      diffuseColor='0.012 0.008 0.004 1',emissiveColor=rgb)
        shape.attrib.update(materialIds=str(mid),visibility='false',castsShadows='false',receiveShadows='false')
    def glow(shape,name,path,types,rgb):
        emitter(shape,name,rgb)
        connect(name,path)
        ET.SubElement(switches,'defaultLight',node=name,lightTypes=types,toggleVisibility='true')

    panel=scene.find(".//TransformGroup[@name='FW_Holmschalter']")
    for _,_,name in DRIVE_SWITCHES:
        shape=panel.find(f"Shape[@name='Holmschalter_{name}']")
        shape.set('name',name)
        emitter(shape,name,DRIVE_LAMPS[name])

    found=set()
    def visit(group,path):
        nonlocal ids
        for j,obj in enumerate(list(group)):
            name=obj.get('name')
            loc=path+[j]
            if name in NIGHT:
                # The overlay follows the live needle and inherits its local rotation.
                ids+=1
                ref='r3dGlow'+name.replace('_','')
                layer=ET.SubElement(obj,'Shape',name=ref,nodeId=str(ids),shapeId=obj.get('shapeId'),
                                    collision='false',clipDistance='25')
                # Each panel has its own local depth axis. Move all radio
                # layers together so the illuminated dial stays behind its markings.
                if name.startswith(('Dachradio_','Holmschalter_')):
                    offset=(.00016,0,0)
                elif name.startswith('Seitenpult_'):
                    offset=(0,.00016,0)
                elif name.startswith('Zeiger'):
                    offset=(0,0,.00016)
                else:
                    offset=(0,S*.00016,-C*.00016)
                layer.set('translation',vec(offset))
                glow(layer,ref,loc+[len(obj)-1],'0 3',NIGHT[name])
                found.add(name)
            elif name.startswith('Kontrolle_'):
                key=name.split('_')[1]
                ref='r3d'+key
                if key in ARROWS:
                    mat=mats.find("Material[@materialId='"+obj.get('materialIds')+"']")
                    indicator_material(mat)
                    mat.find("CustomParameter[@name='colorScale']").set('value','.012 .092 .021')
                    obj.set('castsShadows','false')
                    connect(ref,loc)
                    ET.SubElement(turn,'turnLight'+ARROWS[key],node=ref,uvSlotIndex='1',intensity='1.8')
                    found.add(key)
                if key in LAMPS:
                    glow(obj,ref,loc,*LAMPS[key])
                    found.add(key)
            else:
                visit(obj,loc)
    visit(scene[0],[])
    ET.indent(model)
    assert found==set(NIGHT)|set(ARROWS)|set(LAMPS),found
