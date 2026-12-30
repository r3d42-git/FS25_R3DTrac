"""Recessed halogen optics and rear combination lamps. All dimensions in metres."""
from math import cos, sin, sqrt, tau

from geometry import COLORS
import twinlamps
import halogen

COLORS.update(
    opticChrome=(.52,.56,.58), opticShade=(.23,.25,.26),
    opticBright=(.83,.87,.91), opticBulb=(.96,.89,.73),
    opticGlass=(.76,.85,.89,.20),
    ruby=(.43,.006,.009), rubyShade=(.21,.003,.006), amberShade=(.67,.17,.003),
    rubyGlass=(.64,.006,.008,.38), amberGlass=(1,.32,.004,.37),
    rubyFlash=(1,.058,.032), amberFlash=(1,.62,.074),
    litTop=(1,.96,.85), litAux=(1,.975,.90), litTail=(.85,.008,.005), litBrake=(1,.028,.009),
    litTurnLeft=(1,.36,.008), litTurnRight=(1,.36,.008),
    litWorkFront=(1,.97,.86), litWorkRear=(1,.97,.86))


def _optic(g, x, y, z, width, height, work=None, *, beam=None):
    """The local depth coordinate is zero at the outer edge of the mirror."""
    sign = 1 if z > 0 else -1
    w, h = width/2, height/2
    depth = .035 if work else .052

    def point(u,v,d):
        return x+sign*u, y+v, z+sign*d

    def ring(a,b,r,d):
        points = []
        for i,(u,v) in enumerate(((a-r,b-r),(-a+r,b-r),(-a+r,-b+r),(a-r,-b+r))):
            for j in range(5):
                t = (i+j/4)*tau/4
                points.append(point(u+r*cos(t), v+r*sin(t), d))
        return points

    def join(a,b,mat):
        for i in range(len(a)):
            g.face(mat,[a[i-1],a[i],b[i],b[i-1]])

    rim = ring(w,h,.012,0)
    if work:
        # Keep the entire reflector ahead of the cab's solid eaves.
        back = ring(w+.008,h+.008,.016,-.11)
        g.face('black',back[::-1])
        for a,b,r,d,mat in [
                (.015,.015,.020,-.074,'black'),(.015,.015,.020,-.008,'black'),
                (.011,.011,.016,.001,'rubber'),(.003,.003,.014,.001,'black')]:
            edge = ring(w+a,h+b,r,d)
            join(back,edge,mat)
            back = edge
        join(back,rim,'steel')
        g.face(work,ring(w,h,.012,.003))

    # From a circular socket to a rounded rectangular aperture. The lower
    # facets catch the sky while the upper row reflects the darker ground.
    outer = rim
    for f in (.80,.60,.40,.22,0):
        edge = ring(.010+(w-.010)*f,.010+(h-.010)*f,
                    .010+.002*f,-depth*(1-f*f))
        for i,p in enumerate(outer):
            u,v,_ = p
            mid = (v+outer[i-1][1])/2-y
            mat = 'opticBright' if mid < -.28*h else 'opticShade' if mid > .32*h else 'opticChrome'
            g.face(mat,[outer[i-1],p,edge[i],edge[i-1]])
        outer = edge
    g.face('steel',outer)
    g.rod('steel',point(0,0,-depth),point(0,0,-.021),.008,12)
    g.rod('opticBulb',point(0,0,-.021),point(0,0,-.010),.006,12)
    g.rod('opticChrome',point(0,0,-.010),point(0,0,-.009),.004,12)

    # Narrow flutes across the clear cover, clipped to its rounded corners.
    def strip(u,d):
        v = h-.012+sqrt(max(0,.012**2-max(0,abs(u)-w+.012)**2))
        return point(u,-v,d),point(u,v,d)

    n = halogen.FLUTES if beam else round(width/.007)
    a,b = strip(-w,.0003)
    for i in range(1,2*n+1):
        c,e = strip(-w+w*i/n,.0016 if i%2 else .0003)
        g.face('opticGlass',[a,c,e,b])
        a,b = c,e
    if beam:
        # The lit side follows the prisms just inside the clear cover.
        # Trim the two outer flutes to leave the gasket visible.
        limit = w-.0015
        samples = (-w+w*i/(2*n) for i in range(1,4*n))
        cuts = [-limit, *(u for u in samples if abs(u)<limit), limit]
        for i,u in enumerate(cuts):
            v = h-.015+sqrt(max(0,.012**2-max(0,abs(u)-w+.0135)**2))
            d = -.00075-.00060*cos(tau*n*(.5+u/width))
            c,e = point(u,-v,d),point(u,v,d)
            if i:
                g.face(beam,[a,c,e,b])
            a,b = c,e
    else:
        for v in (-.48*h, .42*h):
            g.box('opticGlass',point(0,v,.0019),(width-.002,.0016,.0004))
    if work:
        for side in (-1,1):
            g.rod('black',point(side*(w+.002),0,-.003),point(side*(w+.002),0,.0036),.005,8)


def _rear(g,s):
    # Local x points outboard on both sides. Lens mouldings share a sloping
    # seam, with the centre triangle recessed between the brake and tail cells.
    def p(u,v,d):
        return s*(1.016+u),1.677+v,-2.150-d

    def face(mat,vertices):
        g.face(mat,vertices[::-1] if s==1 else vertices)

    def rounded(outline):
        # Keep the outline tangent to each straight edge of the moulding.
        result=[]
        for i,(u,v) in enumerate(outline):
            def tangent(j):
                x,y=outline[j%len(outline)]
                f=min(.35,.006/sqrt((x-u)**2+(y-v)**2))
                return (x-u)*f,(y-v)*f
            a,b=tangent(i-1)
            c,d=tangent(i+1)
            for t in (0,.5,1):
                result.append((u+a*(1-t)**2+c*t*t,v+b*(1-t)**2+d*t*t))
            x,y=outline[(i+1)%len(outline)]
            n=1+int(sqrt((x-u)**2+(y-v)**2)/.021)
            result.extend((u+(x-u)*j/n,v+(y-v)*j/n) for j in range(1,n))
        return result

    def join(a,b,mat):
        for i in range(len(a)):
            face(mat,[a[i-1],a[i],b[i],b[i-1]])

    def cover(edge,glass):
        # A continuous lenticular surface, clipped to the sloping seams.
        # Include every corner in the strip boundaries to close the perimeter.
        xs=sorted(set(u for u,v in edge))
        count=round((xs[-1]-xs[0])/.005)
        ticks={xs[0]+(xs[-1]-xs[0])*i/(2*count) for i in range(1,2*count)}
        previous=None
        for x in sorted(ticks.union(xs)):
            ys=[v for u,v in edge if u==x]
            for i,(u,v) in enumerate(edge):
                a,b=edge[i-1]
                if min(a,u)<x<max(a,u):
                    ys.append(b+(v-b)*(x-a)/(u-a))
            t=(x-xs[0])/(xs[-1]-xs[0])
            depth=.0012*4*t*(1-t)+.00065*(1-abs(2*((t*count)%1)-1))
            pair=[p(x,v,depth) for v in (min(ys),max(ys))]
            base=[p(x,v,0) for v in (min(ys),max(ys))]
            if previous:
                face(glass,[previous[0],pair[0],pair[1],previous[1]])
                face(glass,[foot[0],base[0],pair[0],previous[0]])
                face(glass,[base[1],foot[1],previous[1],pair[1]])
            previous,foot=pair,base

    def lens(outline,u0,v0,lit,turn=False):
        shade,base,bright,glass=(('amberShade','amber','amberFlash','amberGlass') if turn
                                 else ('rubyShade','red','rubyFlash','rubyGlass'))
        edge=rounded(outline)
        def ring(scale,d):
            return [p(u0+scale*(u-u0),v0+scale*(v-v0),d) for u,v in edge]

        back=ring(1,-.021)
        for scale,d,col in [(1,-.006,shade),(.984,-.002,base),(.952,0,base),
                            (.908,.0003,shade),(.887,0,base)]:
            rim=ring(scale,d)
            join(back,rim,col)
            back=rim
        aperture=[(u0+.887*(u-u0),v0+.887*(v-v0)) for u,v in edge]
        cover(aperture,glass)

        # Stepped, tinted mirror sectors around a circular incandescent bulb.
        # A set of luminous rings leaves dark breaks in the reflector when on.
        rays=[]
        for u,v in aperture:
            r=sqrt((u-u0)**2+(v-v0)**2)
            rays.append(((u-u0)/r,(v-v0)/r,r))
        def bowl(f,d):
            return [p(u0+x*(.009+f*(r-.009)),v0+y*(.009+f*(r-.009)),d)
                    for x,y,r in rays]
        join(back,bowl(1,-.005),shade)
        for j in range(4):
            f=1-j/4
            d=-.005-j*.003
            a,b=bowl(f,d),bowl(f-.19,d-.004)
            for i,(_,y,_) in enumerate(rays):
                col=(bright if y<-.42 or (i+j)%7==0 else shade if y>.55 else base)
                face(col,[a[i-1],a[i],b[i],b[i-1]])
            join(b,bowl(f-.25,d-.003),shade)
            join(bowl(f-.03,d+.0008),bowl(f-.175,d-.0022),lit)
        face('steel',bowl(0,-.017))
        g.rod('opticChrome',p(u0,v0,-.0168),p(u0,v0,-.011),.008,12)
        g.rod(bright,p(u0,v0,-.0109),p(u0,v0,-.006),.0068,12)
        g.rod('opticBulb',p(u0,v0,-.0059),p(u0,v0,-.005),.0035,10)
        face(lit,bowl(.015,-.004))

    def reflector(edge,u0,v0,d):
        # Corner-cube array in a raised frame below a clear ruby skin.
        def rim(f,z):
            return [p(u0+(u-u0)*f,v0+(v-v0)*f,d+z) for u,v in edge]
        join(rim(1,-.004),rim(1,0),'rubyShade')
        join(rim(1,0),rim(.94,.002),'red')
        join(rim(.94,.002),rim(.88,.002),'ruby')
        face('rubyGlass',rim(.88,.002))
        face('rubyShade',rim(.94,0))
        pitch=.006
        for row in range(-7,8):
            for col in range(-9,10):
                x=u0+pitch*(col+.5*(row%2))
                y=v0+pitch*row
                # Keep the prisms within the inset of the convex bezel.
                for i,(u,v) in enumerate(edge):
                    a,b=edge[i-1]
                    if (u-a)*(y-b)-(v-b)*(x-a)<.007*sqrt((u-a)**2+(v-b)**2):
                        break
                else:
                    corners=[p(x+dx*.0029,y+dy*.0029,d+.00015)
                             for dx,dy in ((1,1),(-1,1),(-1,-1),(1,-1))]
                    for k,mat in enumerate(('rubyShade','ruby','rubyFlash','red')):
                        face(mat,[corners[k-1],corners[k],p(x,y,d+.00175)])

    g.box('black',p(0,0,-.084),(.372,.150,.126),.014)
    g.box('rubber',p(0,0,-.029),(.354,.145,.019),.008)
    g.box('black',p(0,.079,-.073),(.393,.018,.137),.006)
    for side in (-1,1):
        # Folded support cheeks, tapering back to the fender.
        x = side*.188
        cheek = [p(x,.075,-.138),p(x,.075,-.005),p(x,-.069,-.138)]
        g.face('black',cheek)
        g.face('black',cheek[::-1])
        g.rod('black',cheek[1],cheek[2],.006,6)
        for v in (-.034,.034):
            g.rod('steel',p(x,v,-.101),p(x+side*.009,v,-.101),.012,6)

    lens([(.055,-.065),(.148,-.065),(.160,-.055),(.172,0),(.156,.058),
          (.149,.065),(.031,.065)],.103,.006,'litTurnLeft' if s==1 else 'litTurnRight',True)
    lens([(-.172,0),(-.157,-.057),(-.15,-.065),(-.089,-.065),(-.066,.065),
          (-.15,.065),(-.158,.058)],-.122,.006,'litTail')
    lens([(-.087,-.065),(.053,-.065),(.029,.065),(-.064,.065)],-.017,.028,'litBrake')
    reflector(rounded([(-.077,-.057),(.042,-.057),(-.018,.006)]),-.018,-.036,.003)
    for side in (-1,1):
        u=side*.159
        g.rod('rubyShade' if side<0 else 'amberShade',p(u,0,-.005),p(u,0,.0022),.008,16)
        g.rod('opticChrome',p(u,0,.0023),p(u,0,.003),.006,12)
        g.rod('steel',p(u,0,.0031),p(u,0,.0045),.0046,12)
        for w,h in ((.006,.0012),(.0012,.006)):
            g.box('black',p(u,0,.0046), (w,h,.0003 if w>h else .0005))
        for i in range(3):
            g.box('rubyGlass' if side<0 else 'amberGlass',
                  p(-.122 if side<0 else .103,-.045+i*.006,.002),
                  (.046 if side<0 else .076,.0025,.0015),.00065)

    # Separate round retroreflector on the outer corner of the mudguard.
    g.box('black',p(.279,-.289,.190),(.073,.151,.025),.005)
    g.box('black',p(.279,-.254,.166),(.073,.016,.078),.004,-.55)
    g.rod('black',p(.279,-.343,.177),p(.279,-.343,.221),.056,24)
    g.rod('rubyShade',p(.279,-.343,.221),p(.279,-.343,.226),.046,24)
    reflector([(.279+.043*cos(i*tau/32),-.343+.043*sin(i*tau/32))
               for i in range(32)],.279,-.343,.228)


def _indicator(g, side):
    """Continuous amber wraparound lens above the round work lamp."""
    lit = 'litTurnLeft' if side == 1 else 'litTurnRight'
    def p(x,y,z):
        return side*(1.217+x), 2.112+y, .928+z

    # The forward face blends into the side repeater along a 17 mm radius.
    def point(u,v,d):
        if u < .072:
            return p(u-.042,v,.046+d)
        a = min((u-.072)/.017,tau/4)
        return p(.030+(.017+d)*sin(a),v,
                 .029+(.017+d)*cos(a)-max(0,u-.072-.017*tau/4))

    def face(mat,vertices):
        g.face(mat,vertices if side>0 else vertices[::-1])

    length = .072+.017*tau/4+.061
    g.box('black',p(-.006,0,-.013),(.074,.112,.100),.012)
    for sign in (-1,1):
        g.box('rubber',p(.001,sign*.047,-.002),(.094,.012,.095),.005)
    # Amber stepped reflector with two optical centres, visible between flashes.
    for left,right in [(0,.072),(.072+.017*tau/4,length)]:
        u=(left+right)/2
        w=(right-left)/2
        def ring(f,d):
            return [point(u+f*(w-.003)*x,f*.039*y,d)
                    for x,y in [(1,-.82),(1,.82),(.8,1),(-.8,1),
                                (-1,.82),(-1,-.82),(-.8,-1),(.8,-1)]]
        for j in range(4):
            f=1-.21*j
            d=-.003-.0018*j
            a,b,c=ring(f,d),ring(f-.16,d-.0023),ring(f-.21,d-.0018)
            for i in range(8):
                mat='amberFlash' if i in (0,1,7) else 'amberShade' if i in (3,4) else 'amber'
                face(mat,[a[i-1],a[i],b[i],b[i-1]])
                face('amberShade',[b[i-1],b[i],c[i],c[i-1]])
            a,b=ring(f-.02,d+.0005),ring(f-.145,d-.0013)
            for i in range(8):
                face(lit,[a[i-1],a[i],b[i],b[i-1]])
        face('opticChrome',ring(.16,-.010))
        g.rod('opticBulb',point(u,0,-.009),point(u,0,-.004),.004,12)
        g.rod(lit,point(u,0,-.0039),point(u,0,-.0025),.0035,12)

    # Prism ribs run vertically all the way around the corner. Rounded
    # shoulders meet the gasket without exposing the reflector at the edges.
    last=None
    for i in range(65):
        u=length*i/64
        h=.034+sqrt(max(0,.007**2-max(0,.007-min(u,length-u))**2))
        d=.0008*(i%2)+.0012*sin(tau*u/(2*length))
        profile=[(-.046,-.009),(-.046,-.003),(-h-.002,0),(-h,d),
                 (-.021,d+.0014),(0,d+.0018),(.021,d+.0014),
                 (h,d),(h+.002,0),(.046,-.003),(.046,-.009)]
        line=[point(u,v,z) for v,z in profile]
        if last:
            for j,mat in enumerate(('rubber','amberShade','amber','amberGlass','amberGlass',
                                    'amberGlass','amberGlass','amber','amberShade','rubber')):
                face(mat,[last[j],line[j],line[j+1],last[j+1]])
            if .072 < u < .072+.017*tau/4+.002:
                for mat,off,high in [('amberFlash',-.004,.041),(lit,-.003,.034)]:
                    a=length*(i-1)/64
                    face(mat,[point(a,-high,off),point(u,-high,off),
                              point(u,high,off),point(a,high,off)])
        last=line
    for u,sign in [(0,-1),(length,1)]:
        a,b=u,u-sign*.003
        for mat,depth in [('amberShade',-.002),('amber',.0002)]:
            face(mat,[point(min(a,b),-.041,depth),point(max(a,b),-.041,depth),
                      point(max(a,b),.041,depth),point(min(a,b),.041,depth)])
        for v in [-.041,.041]:
            g.rod('rubber',point(u,v,-.009),point(b,v,-.009),.003,8)
    for v in [-.031,.031]:
        g.rod('steel',point(.007,v,.002),point(.007,v,.0035),.0026,10)
        g.box('black',point(.007,v,.0036),(.0038,.0006,.0003))


def build(g):
    g.part('Leuchten')
    for s in (-1,1):
        _optic(g,s*.596,1.143,2.567,.163,.123)
        _optic(g,s*.580,2.906,.931,.192,.086,'litWorkFront')
        _optic(g,s*.670,2.898,-.931,.170,.089,'litWorkRear')
        _rear(g,s)
        _indicator(g,s)
        twinlamps.build(g,s,_optic)
