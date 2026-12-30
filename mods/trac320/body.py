"""Model the 443-inspired shell around the LS22 linkage points."""
import json
from pathlib import Path
from math import atan2, hypot, floor
import sys
sys.path.insert(0,str(Path(__file__).parent))
from geometry import Geometry
import ballast
import cabin
import hood
import flashers
import stacks
import roof
import mirrors
import lamps
import halogen
import lettering
import cockpit
import handwheel
import seat
import passenger
import console
import trac_controls
import cab_controls
import dashlight
import trim
import wipers

def undercarriage(g):
    g.part('Rahmen')
    # Feldwerk's world-space export of the single static shell also contains
    # the chassis rails, gearbox, counterweights and hydraulic fittings.
    points=[]
    tiles=[]
    for line in Path('body.obj').read_text().splitlines():
        if line.startswith('v '):
            points.append(tuple(map(float,line.split()[1:])))
        elif line.startswith('vt '):
            tiles.append(tuple(floor(float(v)) for v in line.split()[1:3]))
        elif line.startswith('f '):
            tri=[points[int(v.split('/')[0])-1] for v in line.split()[1:]]
            if all(y<1.38 and (abs(x)<.68 or (abs(x)<.95 and abs(z)<.49)) for x,y,z in tri):
                # The GIANTS atlas stores the surface type in the UV tile.
                tile=tiles[int(line.split()[1].split('/')[1])-1]
                material={(0,2):'grey',(0,1):'steel',(1,0):'steel',(2,0):'silver',
                          (3,2):'black',(5,0):'rubber'}.get(tile,'grey')
                g.face(material,tri)
    # Leave the central three-point hitch bay open, including the upper
    # link pivot and the full swept area of both bottom arms.
    g.part('Tragrahmen')
    for s in [-1,1]:
        g.box('grey',(s*.36,1.04,.58),(.132,.31,3.84),.035)
        g.box('steel',(s*.431,1.13,.58),(.015,.028,3.78))
        for z in [-1.18,-1.07,-.47,-.36,.51,.62,2.24,2.35]:
            g.rod('steel',(s*.42,1.02,z),(s*.44,1.02,z),.023,6)
        g.box('tank',(s*.57,1.105,0),(.42,.52,.87),.048)
        for z in (-.28,.28):
            g.box('steel',(s*.781,1.1,z),(.028,.48,.044),.006)
        for j in range(3):
            y=.574+.268*j
            x=s*(.984-.054*j)
            g.box('grey',(x,y,.04),(.22,.047,.625),.012)
            for k in range(10):
                g.box('steel',(x,y+.025,-.219+k*.058),(.176,.011,.021),.003)
        for z in (-.26,.34):
            g.rod('grey',(s*1.024,.56,z),(s*.84,1.421,z),.029,8)
    g.box('grey',(0,1.12,2.468),(.96,.194,.22),.02)
    g.box('black',(0,1.245,2.45),(.897,.095,.15),.012)
    g.part('Heckplattform')
    g.box('grey',(0,1.325,-1.076),(1.2,.27,.524),.02)
    g.box('pine',(0,1.5,-1.095),(1.26,.1,.52),.018)
    for j in range(4):
        g.box('grey',(0,1.558,-.915-.12*j),(1.13,.026,.051),.006)
    for s in (-1,1):
        g.box('pine',(s*.567,1.485,-1.61),(.114,.112,.55),.012)
        g.box('grey',(s*.567,1.55,-1.61),(.057,.025,.5),.004)
        g.rod('grey',(s*.56,1.498,-1.621),(s*.738,1.775,-1.453),.026,10)

def deck(g):
    # Removable bed. The slot is 320 mm wide at the cab end and 680 mm
    # at the back. Its flat underside sits above the lift shaft's sweep.
    g.part('Trapez')
    g.box('pine',(0,1.839,-1.167),(1.272,.062,.726),.008)
    for j in range(5):
        g.box('grey',(0,1.878,-.883-.14*j),(1.17,.018,.036),.005)
    for side in (-1,1):
        outline=[(.16,-1.53),(.636,-1.53),(.636,-2.047),(.34,-2.047)]
        if side<0:
            outline.reverse()
        top=[(side*x,1.87,z) for x,z in outline]
        bottom=[(side*x,1.808,z) for x,z in outline]
        g.face('pine',top)
        g.face('pine',bottom[::-1])
        for i in range(4):
            g.face('pine',[top[i],top[i-1],bottom[i-1],bottom[i]])
        g.rod('steel',(side*.163,1.87,-1.53),(side*.343,1.87,-2.047),.008,8)
        for j in range(4):
            z=-1.583-.133*j
            edge=.208+.18*(-1.53-z)/.517
            g.box('grey',(side*(.587+edge)/2,1.878,z),(.587-edge,.018,.036),.005)
        g.box('grey',(side*.566,1.676,-1.204),(.078,.27,.189),.01)
        g.box('grey',(side*.567,1.666,-1.688),(.065,.287,.097),.009)
        for z in (-.857,-1.268,-1.812,-2.009):
            g.rod('steel',(side*.609,1.869,z),(side*.609,1.878,z),.014,6)
    g.rod('steel',(-.163,1.87,-1.53),(.163,1.87,-1.53),.008,8)

def cab(g):
    b,r=g.box,g.rod
    g.part('Kabine')
    b('black',(0,1.416,-.045),(1.745,.106,1.51),.028)
    b('lime',(0,1.64,.718),(1.72,.44,.144),.022)
    b('pine',(0,1.89,.735),(1.778,.106,.133),.012)
    b('lime',(0,1.745,-.766),(1.79,.593,.115),.027)
    b('pine',(0,1.869,-.833),(.885,.16,.026),.008)
    for i in range(-12,13):
        b('black',(i*.033,1.87,-.851),(.014,.122,.01),.003)
    for x in (-.608,.608):
        b('black',(x,1.844,-.832),(.154,.065,.016),.005)
        b('red',(x,1.844,-.846),(.137,.049,.016),.005)
    b('pine',(0,2.038,-.787),(1.816,.072,.118),.01)
    b('black',(0,2.969,0),(1.866,.104,1.776),.027)
    b('lime',(0,3.027,0),(1.912,.098,1.792),.026)
    b('roofTrim',(0,2.98,0),(1.93,.032,1.812),.011)
    b('pine',(0,2.922,.803),(1.828,.088,.096),.012)
    b('pine',(0,2.921,-.816),(1.812,.118,.123),.012)
    b('black',(0,2.893,.805),(.553,.016,.026),.004)
    g.part('Frontscheibe')
    b('glass',(0,2.413,.761),(1.677,1.021,.008))
    g.part('Kabine')
    for s in (-1,1):
        for z in (-.765,.722):
            b('pine',(s*.852,2.181,z),(.095,1.515,.097),.014)
            b('black',(s*.808,2.416,z+.038),(.018,.956,.023),.005)
        # Carry the rear jamb down to the sill. The old lower panel
        # stopped 46.5 mm short of the shut door, exposing the seat.
        b('lime',(s*.855,1.654,-.568),(.078,.453,.454),.005)
        b('pine',(s*.86,2.402,-.385),(.074,1.066,.084),.009)
        b('pine',(s*.867,1.881,-.555),(.082,.094,.422),.005)
        # Recessed seals overlap both edges behind the bevels, including
        # the waist rail. The dry/wet split follows the glazing plane.
        for z in (-.339,.669):
            b('black',(s*.856,2.19,z),(.062,1.49,.036),.003)
        b('glass',(s*.865,2.418,-.58),(.007,1.004,.323))
        b('glass',(s*.695,2.475,-.798),(.29,.88,.008))
        b('pine',(s*.567,2.469,-.798),(.056,.87,.073),.008)
        b('black',(s*.89,1.435,.027),(.077,.076,1.366),.009)
        b('grey',(s*.89,2.02,.755),(.145,.147,.207),.018)
        # Handrails
        r('black',(s*.917,1.54,.665),(s*.97,1.626,.665),.019)
        r('black',(s*.97,1.626,.665),(s*.97,2.234,.665),.019)
        r('black',(s*.97,2.234,.665),(s*.9,2.31,.665),.019)
    stacks.build(g)
    for s in (-1,1):
        g.part('TuerL' if s>0 else 'TuerR',500 if s>0 else 510)
        b('lime',(s*.864,1.659,.166),(.079,.383,1.001),.005)
        b('pine',(s*.874,1.881,.164),(.085,.094,1.007),.005)
        b('pine',(s*.863,2.891,.164),(.069,.057,1.01),.008)
        for z in (-.313,.64):
            b('pine',(s*.864,2.4,z),(.066,1.024,.048),.008)
            b('rubber',(s*.866,2.404,z+.029*(-1 if z>0 else 1)),(.044,.976,.011))
        b('glass',(s*.867,2.4,.163),(.008,.96,.915))
        b('black',(s*.921,1.821,.452),(.04,.054,.202),.012)
        b('steel',(s*.945,1.826,.451),(.013,.023,.163),.004)
        for y in (1.578,2.535):
            r('grey',(s*.902,y,-.35),(s*.902,y+.104,-.35),.017,10)

def fenders(g):
    for s in (-1,1):
        # The short apron is bolted to the step and cab, clear of the steering axle.
        g.part('FluegelVL' if s>0 else 'FluegelVR')
        def sheet(x,w,h,z1,y1,z2,y2,mat='wing'):
            angle=-atan2(y2-y1,z2-z1)
            g.box(mat,(s*x,(y1+y2)/2,(z1+z2)/2),(w,h,hypot(y2-y1,z2-z1)),.006,angle)
        sheet(.952,.556,.052,.365,.965,.808,2.025)
        sheet(1.217,.041,.105,.341,.951,.786,2.035,'edge')
        sheet(.693,.038,.090,.351,.941,.804,2.024,'edge')
        sheet(1.219,.026,.057,.342,.935,.341,.717,'rubber')
        g.box('edge',(s*.951,.867,.342),(.553,.221,.044),.006)
        g.box('steel',(s*.955,.865,.315),(.392,.035,.015),.004)
        for x in (.79,1.116):
            g.rod('steel',(s*x,.865,.295),(s*x,.865,.317),.013,8)
        # Recess for the twin headlamps and amber corner repeaters.
        g.box('wing',(s*.961,2.003,.861),(.566,.058,.260),.009)
        g.box('wing',(s*.963,2.204,.846),(.568,.035,.257),.009)
        g.box('edge',(s*1.207,2.108,.815),(.073,.168,.185),.009)
        g.box('wing',(s*1.046,2.104,.731),(.351,.17,.038),.006)
        for y in (1.104,1.844):
            z=.365+(y-.965)*.443/1.06
            g.rod('steel',(s*1.23,y,z-.025),(s*1.244,y,z-.025),.010,8)
        if s < 0:
            # Right in driving direction. Two bolted angle brackets on top
            # of the light housing. LS25 supplies the plate and its frame.
            g.part('Kennzeichenhalter')
            g.box('black',(-.985,2.328,.958),(.242,.116,.012),.005)
            for x in (-1.069,-.901):
                g.box('black',(x,2.226,.908),(.036,.010,.096),.003)
                g.box('black',(x,2.272,.949),(.036,.101,.010),.003)
                g.rod('steel',(x,2.231,.879),(x,2.238,.879),.009,6)
                g.rod('steel',(x,2.298,.944),(x,2.298,.938),.007,6)
        # Preserve the approved rear profile, crease and ribs.
        g.part('Heckfluegel')
        # Keep the first slope below the lamps. Stop at its lower
        # crease, before the steep return and the rubber mud flap.
        profile=[(-2.339,1.402),(-2.036,1.588),(-2.036,1.764),
                 (-1.912,1.806),(-.969,1.806),(-.727,1.693),(-.524,1.264)]
        for (z,y),(zz,yy) in zip(profile,profile[1:]):
            length=hypot(yy-y,zz-z)
            angle=-atan2(yy-y,zz-z)
            for x,w,h,dy,mat in [(1,.708,.047,0,'lime'),(1.335,.045,.086,-.021,'pine'),
                                  (.668,.04,.074,-.021,'pine')]:
                g.box(mat,(s*x,(y+yy)*.5+dy,(z+zz)*.5),(w,h,length+.014),.005,angle)
        for x in (.79,1.17):
            g.box('pine',(s*x,1.834,-1.384),(.036,.024,.923),.005)

g=Geometry()
undercarriage(g)
deck(g)
cab(g)
fenders(g)
g.part('Motorhaube')
hood.build(g)
roof.build(g)
mirrors.build(g)
lamps.build(g)
flashers.build(g)
lettering.rear_badge(g)
cockpit.build(g)
handwheel.build(g)
seat.build(g)
passenger.build(g)
console.build(g)
trim.steps(g)
trim.pedals(g)
dashlight.build(g)
wipers.build(g)
roof.split_headliner(g)
cabin.split(g)
cab_controls.build(g)
for kg in ballast.STEPS:
    ballast.front(g,kg)
    ballast.rear(g,kg)
trac_controls.build(g)
Path('anchors.json').write_text(json.dumps(g.save('Aufbau.i3d',material_uv=halogen.UV)))
print('Trac',sum(map(len,g.parts.values())),'triangles')
