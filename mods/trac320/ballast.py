"""Cast ballast options on the R3D-trac, metres in GIANTS coordinates."""
import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from lettering import GLYPHS

from ballast_config import STEPS, FRONT_Z, FRONT_STEP, REAR_STEP, DECK_Y, PLAN, PROFILE

EXTRA_GLYPHS={
    'K':(91,[[(0,0),(0,100),(22,100),(22,59),(61,100),(90,100),(46,53),(91,0),
              (62,0),(30,38),(22,30),(22,0)]]),
    'G':(92,[[(0,23),(0,77),(7,92),(21,100),(69,100),(83,94),(90,81),(90,70),
              (68,70),(65,78),(57,80),(30,80),(23,74),(23,26),(30,20),(60,20),
              (68,26),(68,41),(46,41),(46,58),(90,58),(90,19),(83,7),(70,0),(20,0),(7,8)]])}

def casting(g,mat,outline,at,depth,radius,top=False):
    """Closed solid with rounded casting edges. Preserve the concave rear opening."""
    bm=bmesh.new()
    def vertex(u,v,d):
        return bm.verts.new((u,d,v) if top else (u,v,d))
    a,b=([vertex(u,v,d) for u,v in outline] for d in (at,at+depth))
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(len(a)):
        bm.faces.new((a[i-1],a[i],b[i],b[i-1]))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bmesh.ops.bevel(bm,geom=list(bm.edges),offset=radius,segments=3,affect='EDGES')
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    assert all(e.is_manifold for e in bm.edges)
    volume=bm.calc_volume()
    for f in bm.faces:
        g.face(mat,[v.co.copy() for v in f.verts])
    bm.free()
    return volume

def inscription(g,words,x,y,z,height,top=False):
    # On the rear plates, the driver standing behind the machine reads toward the cab.
    glyphs={**GLYPHS,**EXTRA_GLYPHS}
    scale=height/100
    cursor=-.5*(sum(42 if ch==' ' else glyphs[ch][0]+10 for ch in words)-10+12)
    def place(p,d):
        return (x-p.x,y+d,z+p.y) if top else (x+p.x,y+p.y,z+d)
    for ch in words:
        if ch==' ':
            cursor+=42
            continue
        advance,paths=glyphs[ch]
        loops=[[Vector(((cursor+u+.12*v)*scale,(v-50)*scale,0)) for u,v in path]
                for path in paths]
        flat=sum(loops,[])
        for tri in tessellate_polygon(loops):
            a,b,c=[flat[i] if isinstance(i,int) else i for i in tri]
            if (b-a).cross(c-a).z<0:
                b,c=c,b
            g.face('silver',[place(v,.002) for v in (a,b,c)])
        for k,loop in enumerate(loops):
            if (sum(a.x*b.y-b.x*a.y for a,b in zip(loop,loop[1:]+loop[:1]))<0)==(k==0):
                loop.reverse()
            for a,b in zip(loop,loop[1:]+loop[:1]):
                g.face('steel',[place(a,0),place(b,0),place(b,.002),place(a,.002)])
        cursor+=advance+10

def fastener(g,x,y,z,vertical=False,r=.018):
    def p(d):
        return (x,y+d,z) if vertical else (x,y,z+d)
    g.rod('black',p(-.002),p(.003),r*1.72,24)
    g.rod('steel',p(.003),p(.006),r*1.33,20)
    g.rod('grey',p(.006),p(.018),r,6)
    g.rod('steel',p(.018),p(.020),r*.64,12)

def front(g,kg):
    assert kg in STEPS
    g.part('BallastV'+str(kg))
    # Twin brackets tied to the chassis cross member, below the headlamps.
    for s in (-1,1):
        g.box('grey',(s*.333,.808,2.526),(.127,.278,.342),.018)
        g.box('black',(s*.333,.942,2.526),(.148,.042,.296),.009)
        for z in (2.447,2.566):
            g.rod('steel',(s*.389,.836,z),(s*.414,.836,z),.033,6)
    g.box('black',(0,.79,FRONT_Z-.018),(.93,.327,.042),.012)
    count=kg//500
    volume=0
    for i in range(count):
        z=FRONT_Z+i*FRONT_STEP
        volume+=casting(g,'grey',PROFILE,z,FRONT_STEP,.014)
        for s in (-1,1):
            # Cast strengthening flutes on each cheek.
            for j in (-1,1):
                g.box('black',(s*.598,.811,z+FRONT_STEP/2+j*.026),(.008,.166,.024),.004)
        if i:
            g.box('black',(0,.78,z),(.992,.389,.024),.01)
    z=FRONT_Z+count*FRONT_STEP
    for s in (-1,1):
        for y in (.71,.905):
            fastener(g,s*.511,y,z)
        g.box('black',(s*.306,.812,z+.004),(.304,.103,.015),.007)
        g.box('steel',(s*.306,.862,z+.009),(.275,.006,.008),.002)
        g.box('grey',(s*.305,.692,z+.008),(.322,.029,.026),.009)
        g.box('grey',(s*.305,.927,z+.008),(.322,.029,.026),.009)
    inscription(g,'R3D',-.306,.812,z+.012,.060)
    inscription(g,str(kg)+' KG',.306,.812,z+.012,.036)
    # Pin held between two rounded lugs.
    g.box('black',(0,.799,z+.014),(.213,.327,.048),.018)
    for y in (.713,.873):
        casting(g,'grey',[(-.10,z+.02),(.10,z+.02),(.10,z+.119),(.056,z+.162),
                          (-.056,z+.162),(-.10,z+.119)],y-.024,.048,.008,True)
        g.rod('black',(0,y+.024,z+.094),(0,y+.029,z+.094),.039,24)
    g.rod('steel',(0,.666,z+.094),(0,.93,z+.094),.023,24)
    g.rod('grey',(0,.91,z+.094),(0,.933,z+.094),.036,16)
    g.rod('steel',(-.045,.942,z+.094),(.045,.942,z+.094),.009,12)
    g.rod('steel',(0,.928,z+.094),(0,.942,z+.094),.009,12)
    return volume

def rear(g,kg):
    assert kg in STEPS
    g.part('BallastH'+str(kg))
    count=kg//500
    volume=0
    for i in range(count):
        y=DECK_Y+i*REAR_STEP
        volume+=casting(g,'grey',PLAN,y,REAR_STEP,.009,True)
    y=DECK_Y+count*REAR_STEP
    # Tread strips and four mounting bolts line up with the sides of the bed.
    for s in (-1,1):
        for z in (-1.057,-1.906):
            fastener(g,s*.497,y,z,True,.022)
        for x in (.405,.486,.567):
            g.box('black',(s*x,y+.006,-1.503),(.033,.014,.595),.005)
        g.box('black',(s*.306,y+.006,-1.335),(.033,.014,.424),.005)
    for z in (-1.067,-1.163,-1.259):
        g.box('black',(0,y+.006,z),(.496,.014,.032),.005)
    g.box('black',(0,y+.004,-1.383),(.338,.012,.097),.005)
    inscription(g,str(kg)+' KG',0,y+.011,-1.383,.04,True)
    return volume
