"""Right pillar and overhead receiver. Panel coordinates in millimetres."""
from math import sin, cos, tau

LIGHT_SWITCHES = ((110, 'VORN'), (66, 'HINTEN'), (22, 'RUNDUM'))
DRIVE_SWITCHES = (
    (-22, 'ALLRAD', 'r3dDrive4WD'),
    (-66, 'SPERRE V', 'r3dDriveFront'),
    (-110, 'SPERRE H', 'r3dDriveRear'),
)
LABEL_OFFSET = 16
TOGGLE_OFF = -16

def pillar(u,v,d):
    y,z = 2672+v, -358-u
    return ((-644+.162*(y-2700)-.148*(z+358)+d)/1000, y/1000, z/1000)


def radio(u,v,d):
    return ((-418+.36*v+d)/1000, (2868+v)/1000, (-128-u)/1000)


def fit(root,model):
    for row,_,name in DRIVE_SWITCHES:
        toggle=model.find(f".//TransformGroup[@name='FW_{name}Toggle']")
        toggle.set('translation',' '.join(f'{v:.8f}' for v in pillar(13,row,6)))
        toggle.set('rotation',f'0 0 {TOGGLE_OFF}')


def build(g):
    from cockpit import glyphs
    from geometry import COLORS, Geometry
    COLORS.update((name, COLORS['readout']) for _,_,name in DRIVE_SWITCHES)
    # Work in the local panel plane. Transform every triangle to its final
    # slope before export so reflections agree with the machined surfaces.
    panel=Geometry()
    def box(mat,x,y,d,w,h,t,r=0):
        panel.box(mat,(x,y,d),(w,h,t),r)
    def disk(mat,x,y,a,b,r,n=28):
        panel.rod(mat,(x,y,a),(x,y,b),r,n)
    def print_at(text,x,y,d,size,mat='dialPrint'):
        for tri in glyphs(text):
            panel.face(mat,[(x+u*size,y+v*size,d) for u,v in tri])
    def screw(x,y,d):
        disk('steel',x,y,d,d+.9,2.45,12)
        box('black',x,y,d+1,3.3,.57,.25)
    def mount(name,point):
        g.part(name)
        for (_,mat),tris in panel.parts.items():
            for a,b,c,_ in tris:
                g.face(mat,[point(*p) for p in (a,b,c)])
        panel.parts.clear()

    # Six switch rows share the original phenolic plate. The steering dial sits below.
    box('rubber',0,0,-16,67,326,29,5)
    box('binnacle',0,0,-4,63,321,8,3)
    box('black',0,0,.2,57,266,1.3,.45)
    for y in (-149,149):
        for x in (-23,23):
            screw(x,y,0)
    for y in (-88,-44,0,44,88):
        box('gaugeRing' if y==0 else 'grey',0,y,1,45,1.15 if y==0 else .65,.45)
    for y,_ in LIGHT_SWITCHES:
        box('gaugeRing',-14,y,1,23,23,1.4,.6)
        box('readout',-14,y,1.8,21,21,.65,.25)
        panel.rod('silver',(13,y,6),(13,y-5,21),2.6,16)
        panel.rod('black',(13,y-3.8,17),(13,y-7,27),4.8,20)
    for y,_,name in DRIVE_SWITCHES:
        disk('gaugeRing',-14,y,.6,2.1,9)
        disk('readout',-14,y,1.6,2.8,7.3)
        disk(name,-14,y,2.9,3.15,7)
    for y,label in (*LIGHT_SWITCHES, *(row[:2] for row in DRIVE_SWITCHES)):
        print_at(label,0,y-LABEL_OFFSET,1.1,6.1)
        disk('steel',13,y,.6,3,10,6)
        disk('black',13,y,3,5,7.8)
        disk('rubber',13,y,5,7,6)
        disk('ivory',13,y+14,1,1.45,1.1,10)
    for sign in (-1,1):
        for i in range(4):
            box('rubber',0,sign*(136+3*i),.75,35,1.6,1.7,.6)
    mount('Holmschalter',pillar)
    for _,_,name in DRIVE_SWITCHES:
        # Local +X follows the lever shaft. Rotation around local Z tilts it
        # between the lower and upper stops without moving the boot.
        disk('silver',0,0,0,15,2.6,16)
        disk('black',0,0,11,21,4.8,20)
        mount(name+'Toggle',lambda x,y,d: (d*.001,y*.001,-x*.001))

    # Recessed DIN receiver, angled down towards the driver. The back
    # disappears into the overhead pan, the entire dial is below the liner.
    box('rubber',0,0,-54,265,90,104,7)
    box('black',0,0,-10,253,80,19,4)
    for x in (-115,115):
        for y in (-30,30):
            screw(x,y,0)
        for j in range(-4,5):
            box('grey',x,5*j,.5,14,2,2,.75)
    box('gaugeRing',0,0,0,199,62,4,1.5)
    box('black',0,0,2,195,58,3,1)
    box('grey',0,6,4,126,30,2,.8)
    box('readout',0,6,5,123,27,1.5,.6)
    for i in range(41):
        x=-55+2.75*i
        h=6 if i%4==0 else 3.2 if i%2==0 else 2
        box('dialPrint',x,4+h/2,6,.45,h,.38)
    for i in range(6):
        print_at(str(88+i*4),-55+22*i,13.8,6.3,5.1)
    box('ochre',3.3,7,6.55,1.1,22,.55)
    print_at('FM    STEREO',-33,-2,6.25,4.4,'ochre')
    print_at('MHz',48,-2,6.25,4.6)
    for j in range(5):
        x=22*(j-2)
        box('rubber',x,-17,6,20,13,6,1.2)
        box('grey',x,-16.5,9,18,10,2,.7)
        print_at(str(j+1),x,-16.5,10.15,5.6)
    for sign,label in [(-1,'VOL'),(1,'TUNE')]:
        x=sign*79
        disk('gaugeRing',x,2,3,5,15.3)
        disk('rubber',x,2,5,16,13.5,36)
        for j in range(28):
            a=tau*j/28
            disk('grey',x+13.4*cos(a),2+13.4*sin(a),6,15,.57,6)
        disk('grey',x,2,16,17,11.9)
        disk('black',x,2,17,17.4,10.8)
        box('ivory',x,10,17.6,1.4,5,.65)
        print_at(label,x,-19,4,5)
    mount('Dachradio',radio)
