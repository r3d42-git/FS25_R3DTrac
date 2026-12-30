"""Slim cab mirrors around the adapted, curved LS22 mirror surfaces."""
from math import cos, sin, radians, pi
from hood import _rect, _join
from geometry import COLORS

COLORS["backing"] = (.22, .29, .33)


def build(g):
    g.part('Aussenspiegel')
    for s in (-1, 1):
        # Main mirror decals retain their UVs, native shader and viewing angle.
        # The two original meshes differ slightly in yaw and centre position.
        x,z,angle = (1.2756,.7938,25.15) if s==1 else (1.2725,.7932,24.61)
        x-=.045
        z-=.042
        c,t=cos(radians(angle)),sin(radians(angle))
        def surface(u,v,d):
            return (s*(x+c*u+t*d),2.4913+v,z-t*u+c*d)

        def ring(w,h,r,d):
            outline = [surface(u,v,d) for u,v in _rect(-w/2,w/2,-h/2,h/2,r,6)]
            return outline if s>0 else outline[::-1]

        # Reflective glass spans -9.8 to +6.2 mm in depth. Close
        # the aperture from inside its rubber lip, behind the active glass,
        # even when a camera or a graphics setting suppresses reflections.
        outer = ring(.201,.316,.028,.0125)
        centre = surface(0,0,.0105)
        for i,p in enumerate(outer):
            g.face('backing',(centre,p,outer[i-1]))

        # A narrow rolled rubber lip masks the edge of the mirrored glass.
        a=ring(.187,.302,.027,.014)
        for w,h,r,d,mat in [
                (.187,.302,.027,-.015,'rubber'),(.191,.306,.029,-.018,'rubber'),
                (.207,.323,.032,-.018,'black'),(.215,.333,.036,-.013,'black'),
                (.218,.336,.037,-.004,'black'),(.218,.336,.037,.006,'black'),
                (.215,.334,.036,.009,'rubber'),(.215,.334,.036,.013,'black'),
                (.208,.327,.036,.026,'black'),(.190,.311,.041,.039,'black'),
                (.140,.258,.049,.048,'black'),(.067,.181,.028,.052,'black')]:
            b=ring(w,h,r,d)
            _join(g,mat,a,b)
            a=b
        g.face('black',a)

        # The stem bends down from the fixed front pillar, then back up
        # under the housing. The door pivots behind the mounting plate.
        g.box('rubber',(s*.903,2.392,.722),(.028,.176,.064),.010)
        g.box('black',(s*.922,2.392,.722),(.025,.140,.045),.009)
        for h in (2.326,2.458):
            g.rod('steel',(s*.918,h,.722),(s*.938,h,.722),.008,6)
        g.rod('black',(s*.936,2.306,.722),(s*.936,2.433,.722),.019,16)
        g.rod('steel',(s*.936,2.300,.722),(s*.936,2.309,.722),.015,12)
        end=surface(0,-.153,.016)
        bends=[(.936,2.312)]
        for i in range(9):
            a=pi*i/16
            bends.append((.989-.053*cos(a),2.302-.053*sin(a)))
        for i in range(9):
            a=pi*i/16
            bends.append((abs(end[0])-.052+.052*sin(a),2.301-.052*cos(a)))
        bends.append((abs(end[0]),end[1]))
        points=[(s*u,h,.722+(end[2]-.722)*(u-.936)/(abs(end[0])-.936)) for u,h in bends]
        for a,b in zip(points,points[1:]):
            g.rod('black',a,b,.0115,12)
        g.rod('rubber',surface(0,-.181,.016),surface(0,-.160,.016),.021,16)
        g.rod('black',surface(0,-.176,.016),surface(0,-.151,.016),.018,16)
