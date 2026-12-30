"""Satin instrument binnacle with turned rims, printed dials and recessed glass."""
from math import sin,cos,tau,radians
import bpy
from functools import lru_cache
from geometry import COLORS
from instruments import point as p, GAUGES, ANGLE, lamp_position

COLORS.update(binnacle=(.094,.056,.046),lip=(.245,.203,.158),dial=(.024,.028,.031),
              gaugeRing=(.15,.146,.13),dialPrint=(.94,.885,.693),dialGlass=(.44,.55,.63,.066),
              pointer=(1,.945,.701),ochre=(.99,.407,.056),greenBand=(.102,.52,.205),
              warn=(.695,.056,.025),deepRed=(.21,.026,.014),deepGreen=(.021,.096,.043),
              deepBlue=(.018,.068,.134),readout=(.008,.014,.013))

@lru_cache(None)
def glyphs(text):
    # Tessellate once at unit scale so the dial markings need no external fonts at runtime.
    cu=bpy.data.curves.new('Skala','FONT')
    cu.body=text
    cu.align_x='CENTER'
    cu.align_y='CENTER'
    cu.resolution_u=3
    cu.fill_mode='BOTH'
    obj=bpy.data.objects.new('Skala',cu)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    mesh=bpy.data.meshes.new_from_object(obj)
    mesh.calc_loop_triangles()
    triangles=[]
    for tri in mesh.loop_triangles:
        a,b,c=(mesh.vertices[i].co for i in tri.vertices)
        if (b-a).cross(c-a).z>0:
            triangles.append([(q.x,q.y) for q in (a,b,c)])
    bpy.data.meshes.remove(mesh)
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.curves.remove(cu)
    assert triangles,text
    return triangles

def build(g):
    g.part('Instrumente')
    def text(t,x,y,size,z=.010,mat='dialPrint'):
        for tri in glyphs(str(t)):
            g.face(mat,[p(x+u*size,y+v*size,z) for u,v in tri])
    def box(mat,x,y,z,w,h,d,r=0):
        g.box(mat,p(x,y,z),(w,h,d),r,radians(ANGLE))
    def disc(mat,x,y,r,z1,z2,n=48):
        g.rod(mat,p(x,y,z1),p(x,y,z2),r,n)
    def strip(mat,x,y,r1,r2,a1,a2,z,steps=1):
        for i in range(steps):
            a,b=[radians(a1+(a2-a1)*j/steps) for j in (i,i+1)]
            g.face(mat,[p(x+r*sin(t),y+r*cos(t),z) for r,t in
                        ((r1,a),(r1,b),(r2,b),(r2,a))])
    def scale(x,y,r,start,end,n,major,labels,size=.008,ink='dialPrint'):
        for i in range(n+1):
            t=start+(end-start)*i/n
            big=i%major==0
            delta=(.00082 if big else .00036)/r*57.2958
            strip(ink,x,y,r*(.898 if big else .946),r,t-delta,t+delta,.0103)
            if big and labels:
                text(labels[i//major],x+r*.795*sin(radians(t)),y+r*.795*cos(radians(t)),size,.0106,ink)
    # A shallow raised perimeter with sloped shoulders and a steering-column cutout.
    outline=[(-.254,-.123),(-.068,-.123),(-.056,-.069),(-.048,-.061),
             (.048,-.061),(.056,-.069),(.068,-.123),(.254,-.123),
             (.266,-.111),(.269,.049),(.259,.083),(.237,.106),(.155,.149),
             (.117,.155),(-.117,.155),(-.155,.149),(-.237,.106),(-.259,.083),
             (-.269,.049),(-.266,-.111)]
    def edge(scale,z):
        return [p(x*scale,y*scale,z) for x,y in outline]
    # The fan centre lies in the upper part of the panel. Split the two
    # lower wings explicitly to keep the column recess open.
    def face(scale,z,back=False):
        pts=edge(scale,z)
        for indices in [(0,1,2,3,19),(4,5,6,7,8), (19,3,4,8,9,10,11,12,13,14,15,16,17,18)]:
            # Triangulate concave edges in panel space.
            from mathutils.geometry import tessellate_polygon
            from mathutils import Vector
            loop=[Vector((*outline[i],0)) for i in indices]
            for tri in tessellate_polygon([loop]):
                ids=[i if isinstance(i,int) else loop.index(i) for i in tri]
                a,b,c=(loop[i] for i in ids)
                if ((b-a).cross(c-a).z<0) != back:
                    ids.reverse()
                g.face('black' if back else 'binnacle',[pts[indices[i]] for i in ids])
    face(.94,-.106,True)
    prev=edge(.94,-.106)
    for f,d,m in [(.992,-.027,'black'),(1,-.011,'binnacle'),(1,-.003,'lip'),
                  (.99,.001,'lip'),(.982,.001,'lip'),(.973,0,'binnacle')]:
        current=edge(f,d)
        for j in range(len(prev)):
            g.face(m,[prev[j-1],prev[j],current[j],current[j-1]])
        prev=current
    face(.973,0)
    for x in [-.118,.118]:
        disc('rubber',x,.057,.083,-.002,.007,80)
        disc('dial',x,.057,.075,.006,.009,80)
        # Recessed bezel, inner polished chamfer and lightly tinted flat cover.
        for r,z,R,Z,mat in [(.080,.006,.081,.013,'gaugeRing'),(.081,.013,.079,.025,'black'),
                            (.079,.025,.077,.027,'rubber'),(.077,.027,.074,.027,'black'),
                            (.074,.027,.073,.023,'gaugeRing'),(.073,.023,.073,.009,'black')]:
            for i in range(80):
                a,b=tau*i/80,tau*(i+1)/80
                g.face(mat,[p(x+t*cos(q),.057+t*sin(q),d) for t,d,q in
                            [(r,z,a),(r,z,b),(R,Z,b),(R,Z,a)]])
        strip('dialGlass',x,.057,0,.073,0,360,.0248,80)
        strip('gaugeRing',x,.057,.070,.0706,0,360,.0095,80)
    x,y=.118,.057
    scale(x,y,.069,-126,126,70,10,range(0,71,10),.011)
    strip('warn',x,y,.0692,.071,-126+252*65/70,126,.0104,8)
    strip('greenBand',x,y,.045,.048,-25.2,33.6,.0102,24)
    strip('warn',x,y,.045,.048,67.2,126,.0102,24)
    scale(x,y,.044,-126,126,30,5,range(0,31,5),.0085)
    text('km/h',x,y-.020,.008)
    text('x100  1/min',x,y+.019,.0066)
    box('gaugeRing',x,.019,.010,.057,.019,.0015,.0006)
    box('readout',x,.019,.011,.054,.016,.001)
    for name,legend in [('Fuel','DIESEL'),('Adblue','DEF'),('Temp','°C'),('Air','LUFT')]:
        u,v,d,length,lo,hi,a,b=GAUGES[name]
        r=length+.001
        if name=='Air':
            # Small central air-pressure scale.
            r=.021
            scale(u,v,r,a,b,10,2,['0','2','4','6','8','10'],.005)
            text('bar',u,v-.009,.0058)
        else:
            scale(u,v,r,a,b,8,4,['40','80','120'] if name=='Temp' else ['0','½','1'],.0064)
            red_start=b-18 if name=='Temp' else a
            strip('warn',u,v,r-.001,r+.001,red_start,red_start+18,.0107,6)
            text(legend,u,v-.009,.0065)
    # Recessed live lamp row, instrument readouts and fasteners.
    box('black',-.172,-.090,.001,.088,.054,.006,.002)
    for k,mat in enumerate(('deepGreen','deepGreen','deepGreen','deepBlue','deepRed','deepRed')):
        box(mat,*lamp_position(k),.004,.024,.021,.003,.001)
    box('rubber',.168,-.091,.001,.103,.030,.006,.002)
    for u,w in [(.151,.055),(.195,.027)]:
        box('readout',u,-.091,.004,w,.022,.002)
    text('1/min',.151,-.112,.009,.002)
    text('GANG',.195,-.112,.009,.002)
    for x in [-.233,.233]:
        for y in [-.095,.059]:
            disc('steel',x,y,.005,0,.003,16)
            box('black',x,y,.0033,.006,.001,.0005)
            box('black',x,y,.0034,.001,.006,.0005)
    # Printed distance chart like the small centre plate on period tractors.
    box('rubber',0,.061,.001,.076,.155,.005,.002)
    for x in [-.030,0,.030]:
        box('dialPrint',x,.030,.004,.00075,.072,.0004)
    for i in range(6):
        box('dialPrint',0,.066-i*.0144,.004,.060,.00075,.0004)
    for i,k in enumerate([0,5,10,20,40]):
        text(k or 'km/h',-.015,.059-i*.0144,.0088,.0045)
        text(round(k*1000/60) if k else 'm/min',.015,.059-i*.0144,.0082,.0045)
    # Each moving pointer has its own origin. Its parent carries the panel tilt.
    for name,(u,v,d,length,*_) in GAUGES.items():
        disc('rubber',u,v,.0075 if name=='Speed' else .0045,.011,.023,24)
        if name=='Speed':
            disc('gaugeRing',u,v,.0047,.022,.0238,24)
    for name,(_,_,_,length,*_) in GAUGES.items():
        g.part('Zeiger'+name)
        ink='ochre' if name=='RPM' else 'pointer'
        width=.0024 if name in ('RPM','Speed') else .0013
        xy=[(-width,-length*.19),(width,-length*.19),(.00065,length),(-.00065,length)]
        a=[(x,y,0) for x,y in xy]
        b=[(x,y,.001) for x,y in xy]
        g.face(ink,a[::-1])
        g.face(ink,b)
        for i in range(4):
            g.face(ink,[a[i-1],a[i],b[i],b[i-1]])
