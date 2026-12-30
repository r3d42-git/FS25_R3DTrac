"""Instrument face and pivot positions in metres, viewed from the driver's seat."""
from math import cos, sin, radians
from xml.etree import ElementTree as ET

ANGLE=34
C,S=cos(radians(ANGLE)),sin(radians(ANGLE))
def point(x,y,d):
    return -x, 2.164+C*y+S*d, .348+S*y-C*d

def vec(v):
    return ' '.join(f'{x:.7g}' for x in v)

# Origin, depth, needle length, dial limits and sweep (degrees clockwise from noon).
GAUGES={
    'Speed':(.118,.057,.020,.068,0,70,-126,126),
    'RPM':(.118,.057,.017,.044,0,3000,-126,126),
    'Temp':(-.085,.072,.017,.028,40,120,-53,53),
    'Fuel':(-.118,.017,.017,.027,0,390,-65,65),
    'Adblue':(-.151,.072,.017,.028,0,45,-53,53),
    'Air':(-.118,.061,.019,.020,0,3000,-110,110),
}
DIGITS={397:(.118,.019,.011),399:(.151,-.091,.012),400:(.195,-.091,.012)}

def lamp_position(index):
    return -.199+.027*(index%3), -.078-.025*(index//3)

def fit(root,model):
    chassis=model.find('Scene')[0][0]
    nodes={int(n.get('nodeId')):n for n in model.find('Scene').iter() if n.get('nodeId')}
    for i,(u,v,size) in DIGITS.items():
        p=point(u,v-.003,.014 if i==397 else .006)
        nodes[i].set('translation',vec(tuple(a-b for a,b in zip(p,(.01,2.248,.412)))))
        nodes[i].set('rotation',f'-{ANGLE} 180 0')
        dash=root.find("motorized/dashboards/dashboard[@node='"+nodes[i].get('name')+"']")
        dash.set('textSize',str(size))
    for key in ('dialGlass','gaugeRing'):
        mat=model.find(f"Materials/Material[@name='fw_{key}']")
        if key=='dialGlass':
            mat.set('alphaBlending','true')
            mat.set('specularColor','0.08 1 0')
        elif key=='gaugeRing':
            mat.set('specularColor','0.23 1 0.7')
    mapping=root.find('i3dMappings')
    # Separate local Z rotation from the tilt of each instrument.
    for name,(u,v,d,length,lo,hi,start,end) in GAUGES.items():
        index=next(i for i,e in enumerate(chassis) if e.get('name')=='FW_Zeiger'+name)
        group=chassis[index]
        group.set('translation',vec(point(u,v,d)))
        group.set('rotation',f'-{ANGLE} 180 0')
        assert len(group)==1
        needle=group[0]
        needle.set('rotation',f'0 0 {-start}')
        needle.set('castsShadows','false')
        ref='r3dNeedle'+name
        ET.SubElement(mapping,'i3dMapping',id=ref,node=f'0>0|{index}|0')
