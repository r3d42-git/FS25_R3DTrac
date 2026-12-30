"""Cabin controls built in our own millimetre layout. No decal atlas required."""
from math import cos, sin, hypot, radians
from xml.etree import ElementTree as ET

import selector
from instruments import lamp_position, point, vec

# Left to right, then top to bottom. Dedicated materials keep the channels independent.
SIGNALS = (
    ('dashboardTurnL', 'r3dSignalLeft', '.04 1 .105'),
    ('dashboardTurnR', 'r3dSignalRight', '.04 1 .105'),
    ('dashboardLights', 'r3dSignalRoad', '.04 1 .105'),
    ('dashboardFullbeam', 'r3dSignalBeam', '.04 .26 1'),
    ('dashboardHazard', 'r3dSignalHazard', '1 .035 .012'),
    ('parkDecalMain', 'r3dSignalPark', '1 .035 .012'),
)
AUX = (
    ('iconWorklightFront_decals','r3dSignalWorkFront','.12 .95 .29'),
    ('iconWorklightBack_decals','r3dSignalWorkRear','.12 .95 .29'),
    ('iconBeaconlight_decals','r3dSignalBeacon','1 .46 .025'),
    ('cabinDecalLight','r3dSteeringScale','.93 .91 .80'),
)
PORTS = (
    (206,1487,-1727.876),(206,1432,-1727.454),(160,1487,-1727.876),(160,1432,-1727.454),
    (114,1487,-1727.876),(114,1432,-1727.454),(-160,1487,-1729.099),(-160,1432,-1729.099),
    (-207,1487,-1729.099),(-207,1432,-1729.099),(-214,1165,2567.24),(-164,1165,2567.062),
    (149,1165,2565.694),(149,1110,2565.546),
)


def build(g):
    from geometry import COLORS
    g.part('Meldeleuchten')

    def fill(*points):
        g.face(mat, [project(x,y) for x,y in points])

    def line(x,y,a,b,width=1.35):
        d=width/(2*hypot(a-x,b-y))
        u,v=(y-b)*d,(a-x)*d
        fill((x-u,y-v),(a-u,b-v),(a+u,b+v),(x+u,y+v))

    def arc(x,y,r,start=0,end=360,width=1.25):
        n=max(6,round((end-start)/9))
        def pair(i):
            t=radians(start+(end-start)*i/n)
            return [(x+q*cos(t),y+q*sin(t)) for q in (r-width/2,r+width/2)]
        for i in range(n):
            fill(*pair(i),*reversed(pair(i+1)))

    def parking():
        arc(0,0,6.45)
        for start in (142,-38):
            arc(0,0,8.85,start,start+76)
        line(-1.85,-3.85,-1.85,3.8)
        line(-1.85,3.15,.55,3.15)
        arc(.55,1.4,1.75,-90,90)
        line(-1.85,-.35,.55,-.35)

    for i,(_,mat,rgb) in enumerate(SIGNALS):
        COLORS[mat]=tuple(.09*float(c) for c in rgb.split())
        cx,cy=lamp_position(i)
        def project(x,y):
            return point(cx+x*.001,cy+y*.001,.0061)
        if i<2:
            s=1 if i else -1
            line(-8*s,0,1.6*s,0,3.1)
            tri=[(s*1.6,-6.5),(s*9,0),(s*1.6,6.5)]
            fill(*(tri if s>0 else tri[::-1]))
        elif i in (2,3):
            arc(1,0,6,-90,90,1.5)
            line(1,-6.7,1,6.7,1.5)
            for y in (-4.2,-1.4,1.4,4.2):
                line(-8,y-(2.5 if i==2 else 0),-1,y,1.25)
        elif i==4:
            for a,b in [((-8,-6),(0,7)),((0,7),(8,-6)),((8,-6),(-8,-6))]:
                line(*a,*b,1.65)
            line(0,-1.5,0,3,1.6)
            line(0,-4,0,-2.6,1.6)
        else:
            parking()

    # Right pillar. The light cone faces the working end of the tractor.
    from cab_controls import LIGHT_SWITCHES, pillar
    for (row,_),(_,mat,rgb) in zip(LIGHT_SWITCHES,AUX[:3],strict=True):
        COLORS[mat]=tuple(.09*float(c) for c in rgb.split())
        def project(x,y):
            return pillar(-14+x,row+y,2.52)
        if mat=='r3dSignalBeacon':
            line(-7,-6,7,-6,2)
            line(-4,-6,-4,0)
            line(4,-6,4,0)
            arc(0,0,4,0,180)
            for deg in (0,45,90,135,180):
                a=radians(deg)
                line(6*cos(a),6*sin(a),9*cos(a),9*sin(a))
        else:
            s=1 if mat=='r3dSignalWorkFront' else -1
            arc(s,0,5.5,-90 if s==1 else 90,90 if s==1 else 270)
            line(s,-5.7,s,5.7)
            for i in (-1,0,1):
                line(-s*1.5,i*2.9,-s*8,i*5.2-2)

    mat='dialPrint'
    g.part('Blinkstock',421)
    g.rod('black',(-.024,2.243,.165),(-.132,2.249,.149),.006,16)
    g.rod('rubber',(-.048,2.244,.161),(-.071,2.246,.158),.010,16)
    g.box('black',(-.153,2.249,.149),(.062,.025,.023),.005)
    for x in (-.175,-.170,-.165):
        g.box('rubber',(x,2.249,.149),(.002,.026,.024),.0008)
    def project(x,y):
        return ((-153-x)*.001,(2249+y+.14*x)*.001,(136.9)*.001)
    line(-8,0,8,0,1.4)
    for s in (-1,1):
        for d in (-1,1):
            line(s*8,0,s*4,d*3.1)
    g.part('Wischstock')
    def project(x,y):
        return ((145-x)*.001,(2249+y-.12*x)*.001,(137.4+.2*x-.02*y)*.001)
    arc(0,-5,9,47,133)
    for s in (-1,1):
        line(6*s,1.7,4*s,-4,1)
    line(-4,-4,4,-4,1)
    line(0,-4,3,3,1.2)

    from cockpit import glyphs
    def text(label,x,y,size):
        for tri in glyphs(label):
            fill(*[(x+size*u,y+size*v) for u,v in tri])

    # The rear escape marker follows the window. Both faces are opaque.
    g.part('Notausstieg',486)
    mat='exitGreen'
    COLORS[mat]=(.012,.205,.083)
    g.box(mat,(-.30,2.123,-.8033),(.111,.045,.0012),.00045)
    def project(x,y):
        return ((-300+x)*.001,(2123+y)*.001,-.80248)
    mat='white'
    text('EXIT',19,0,29)
    line(-43,0,-12,0,4)
    for s in (-1,1):
        line(-43,0,-31,11*s,4)

    # Each hydraulic cap has a local pin. Preserve its opening animation.
    for index,(cx,cy,cz) in enumerate(PORTS):
        pair=index//2+1
        g.part('Anschluss'+str(index+1),207+3*index)
        facing=1 if cz>0 else -1
        def project(x,y):
            return ((cx+facing*x)*.001,(cy+y)*.001,(cz+facing*.2)*.001)
        text(str(pair),-3.5,0,16)
        direction=1 if index%2 else -1
        line(5,-5,5,5,1.7)
        for s in (-1,1):
            line(5,direction*5,5+s*3,direction,1.5)

    selector.build(g)


def fit(root,model):
    from simplify import paths
    scene=model.find('Scene')
    seat=scene.find(".//TransformGroup[@nodeId='285']")
    # These groups were imported at the seat with keep_world. Put the pivots
    # at the top of the rubber boot and at the pin below the throttle slot.
    for name,pivot in [('Fahrhebel',(-.316,2.174,.053)),('Handgas',(-.286,2.065,-.081))]:
        axis=seat.find(f"TransformGroup[@name='FW_{name}']")
        assert not axis.get('rotation') and all(not n.get('translation') for n in axis)
        offset=tuple(map(float,axis.get('translation').split()))
        axis.set('translation',vec(tuple(a+b for a,b in zip(pivot,offset))))
        for n in axis:
            n.set('translation',vec(tuple(-v for v in pivot)))
    lever=seat.find("TransformGroup[@name='FW_Fahrhebel']")
    hand=ET.SubElement(lever,'TransformGroup',name='r3dRightGrip',
                       nodeId=str(1+max(int(n.get('nodeId','0')) for n in scene.iter())),
                       translation='0 .072 .017',rotation='49 75 146')
    axis=selector.fit(root,model)
    loc={node:path for path,node in paths(scene)}
    def bind(ref,n):
        assert root.find(f"i3dMappings/i3dMapping[@id='{ref}']") is None, ref
        ET.SubElement(root.find('i3dMappings'),'i3dMapping',id=ref,node=loc[n.get('nodeId')])
    bind(selector.REF,axis)
    bind('r3dRightGrip',hand)
    bind('r3dDriveLever',lever)
    bind('r3dHandThrottle',seat.find("TransformGroup[@name='FW_Handgas']"))
    for old,ref,rgb in SIGNALS+AUX:
        group='Lenkwahl' if old=='cabinDecalLight' else 'Meldeleuchten'
        shape=scene.find(f".//Shape[@name='{group}_{ref}']")
        shape.set('castsShadows','false')
        bind(ref,shape)
        mat=model.find("Materials/Material[@materialId='"+shape.get('materialIds')+"']")
        assert mat.get('name')=='fw_'+ref
        mat.attrib.pop('diffuseColor')
        mat.attrib.update(customShaderId='4',customShaderVariation='staticLight')
        for k,v in [('baseColor','.015 .017 .013 1'),('emitColor',rgb+' 1'),('lightControl','0')]:
            ET.SubElement(mat,'CustomParameter',name=k,value=v)
        for k,f in [('Texture','11'),('Normalmap','8'),('Glossmap','3')]:
            ET.SubElement(mat,k,fileId=f)
