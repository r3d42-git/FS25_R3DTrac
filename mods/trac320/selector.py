"""Steering dial on the right pillar and plain rear cab trim, in metres."""
from math import cos, radians, sin, tau
from xml.etree import ElementTree as ET

# LS25 state order: all wheels, front only, crab left, crab right.
ANGLES = (22.5, -22.5, 67.5, -67.5)
CENTRE = (-.666, 2.454, -.363)
REF = 'r3dSteeringDial'


def build(g):
    from geometry import Geometry, COLORS
    from cockpit import glyphs

    # A continuous liner under the rear glass and a flat return to the
    # right door. The switch housing used to close these openings.
    g.part('Heckpolster')
    g.box('rubber',(0,1.743,-.705),(1.644,.590,.048),.009)
    g.box('grey',(0,2.018,-.704),(1.648,.063,.078),.008)
    g.box('rubber',(-.783,2.139,-.371),(.114,.562,.105),.009)
    g.box('grey',(-.669,1.679,-.497),(.304,.415,.384),.014)
    g.box('rubber',(-.669,1.89,-.497),(.307,.022,.39),.006)
    g.box('grey',(-.669,1.902,-.498),(.295,.009,.375),.004)

    # Construct the face in the XY plane, then mount it with depth along
    # cab X. The datum for both the knurled grip and its scale is the pin.
    plate=Geometry()
    def mount(group):
        g.part(group)
        for (_,mat),triangles in plate.parts.items():
            for a,b,c,_ in triangles:
                g.face(mat,[(d*.001,v*.001,-u*.001) for u,v,d in (a,b,c)])
        plate.parts.clear()

    def disc(mat,r,lo,hi):
        plate.rod(mat,(0,0,lo),(0,0,hi),r,48)

    plate.box('rubber',(0,6,-17),(87,87,33),5)
    plate.box('binnacle',(0,6,-2),(84,84,5),2)
    plate.box('black',(0,6,.45),(80,80,.95),.4)
    for x in (-35,35):
        for y in (-29,41):
            plate.rod('steel',(x,y,.9),(x,y,1.8),2.3,16)
            plate.box('black',(x,y,1.9),(3,.55,.3))
    disc('gaugeRing',20.5,.9,2.6)
    disc('black',19.1,2.6,3.8)
    disc('steel',15,3.8,5.1)
    paint='r3dSteeringScale'
    COLORS[paint]=(.75,.73,.60)

    def stroke(x,y,dx,dy,w=1.1):
        a,b=x-dx/2,y-dy/2
        c,d=x+dx/2,y+dy/2
        q=.5*w/(dx*dx+dy*dy)**.5
        u,v=-dy*q,dx*q
        plate.face(paint,[(a-u,b-v,1.14),(c-u,d-v,1.14),
                          (c+u,d+v,1.14),(a+u,b+v,1.14)])

    for deg,(front,rear) in zip(ANGLES,[(1,-1),(1,0),(-1,-1),(1,1)],strict=True):
        u,v=-sin(radians(deg)),cos(radians(deg))
        stroke(23*u,23*v,3*u,3*v,1.65)
        x,y=32*u,32*v
        stroke(x,y,0,7)
        for dy,slope in [(3.5,front),(-3.5,rear)]:
            stroke(x,y+dy,8,0)
            for dx in (-4,4):
                stroke(x+dx,y+dy,2.3*slope,4.6,2.2)
    for t in glyphs('LENKUNG'):
        plate.face(paint,[(x*7,-26+y*7,1.14) for x,y in t])
    mount('Lenkwahl')

    disc('rubber',15.8,5,11)
    disc('black',15,11,13)
    for i in range(24):
        a=tau*i/24
        x,y=15.7*cos(a),15.7*sin(a)
        plate.rod('black',(x,y,5.6),(x,y,10.6),.83,8)
    plate.box('grey',(0,2,17),(12,33,12),2.7)
    plate.box('black',(0,2,23),(9,29,1.4),.6)
    plate.box('ochre',(0,10,23.8),(2.7,10,.65),.3)
    plate.face('ochre',[(-3.25,14.4,24.15),(3.25,14.4,24.15),(0,18,24.15)])
    mount('LenkwahlGriff')


def fit(root,model):
    scene=model.find('Scene')
    base=scene.find(".//TransformGroup[@name='FW_Lenkwahl']")
    grip=scene.find(".//TransformGroup[@name='FW_LenkwahlGriff']")
    for group in (base,grip):
        group.set('translation',' '.join(map(str,CENTRE)))
        group.set('rotation','0 -8.42 -9.1')
    children=list(grip)
    grip[:]=[]
    axis=ET.SubElement(grip,'TransformGroup',name=REF,
                       nodeId=str(1+max(int(n.get('nodeId','0')) for n in scene.iter())))
    axis.extend(children)
    return axis
