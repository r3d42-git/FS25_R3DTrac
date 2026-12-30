"""Pressed steel nose and radiator shell for the custom 320, in metres."""

from math import cos, sin, tau
import emblem
import lettering


def _rect(left, right, bottom, top, radius, steps=4):
    """CCW outline with matching corner samples, also for sharp outer edges."""
    result = []
    for i, (x, y) in enumerate(((right-radius, bottom+radius), (right-radius, top-radius),
                                (left+radius, top-radius), (left+radius, bottom+radius))):
        for j in range(steps+1):
            t = (i-1+j/steps)*tau/4
            result.append((x+radius*cos(t), y+radius*sin(t)))
    return result


def _join(g, mat, a, b):
    for i in range(len(a)):
        g.face(mat, (a[i-1], a[i], b[i], b[i-1]))


def _height(z):
    return 2.140 - .034*(z-.790)


def _rake(y):
    # The upper lip projects forward a little over the lamp carrier.
    return .090*(y-1.446)


def _bonnet(g):
    # Rolled edge of the lid, with a narrow shadow gap above the side skin.
    def lid(z):
        h = _height(z)
        half = [(.460, h-.092), (.465, h-.086), (.465, h-.062),
                (.462, h-.045), (.454, h-.030), (.441, h-.017),
                (.426, h-.009), (.406, h-.005), (.329, h-.002)]
        return [(x,y,z) for x,y in half+[(0,h)]+[(-x,y) for x,y in reversed(half)]]

    a, b = lid(.789), lid(2.542)
    g.face('cap', a[::-1])
    _join(g, 'cap', a, b)
    g.face('cap', b)
    g.box('rubber', (0, 1.624, 1.641), (.831, .747, 1.727), .012)
    g.box('pine', (0, 1.236, 1.629), (.858, .071, 1.675), .009)
    # A shallow stamped blister ahead of the silencer. The front ramp is
    # longer than the rear, with radiused folds on both sides.
    def blister(z, w, rise):
        h = _height(z)
        half = [(w, h-.009), (w-.012, h+.16*rise), (w-.049, h+.85*rise),
                (w-.063, h+rise-.002)]
        return [(x,y,z) for x,y in half+[(0,h+rise)]+[(-x,y) for x,y in reversed(half)]]

    a = blister(1.934, .289, .001)
    g.face('cap', a[::-1])
    for section in ((1.949,.304,.012), (1.979,.309,.050), (1.997,.309,.056),
                    (2.307,.309,.056), (2.334,.308,.052), (2.463,.300,.009),
                    (2.491,.284,.001)):
        b = blister(*section)
        _join(g, 'cap', a, b)
        a = b
    g.face('cap', a)


def _side(g, s):
    # Local coordinates run from cab to grille. The lower skirt is folded
    # inward. Its edge and the vertical joint follow the change in angle.
    def world(z, y, depth=0):
        return (s*(.457 - .155*max(0, 1.488-y) - depth), y, z)

    def skin(points):
        return points[::-1] if s > 0 else points

    def seam(y):
        return 2.247 - .132*abs(y-1.488)

    def pin(z, y):
        x, _, _ = world(z, y)
        for mat, r, h in [('lime',.019,.003), ('steel',.010,.005), ('silver',.006,.007)]:
            g.rod(mat, (x,y,z), (x+s*h,y,z), r, 12 if r>.01 else 6)

    # Stamp the name field into a single sheet. The narrow transition and
    # the flat floor share an edge, so no second skin lies behind the type.
    def field(inset, radius, depth):
        points = []
        for u,v in _rect(inset, 1.449-inset, inset, .556-inset, radius):
            z = .794 + u*(seam(1.488+v)-.798)/1.449
            y = 1.488 + v*(_height(z)-.096-1.488)/.556
            points.append(world(z,y,depth))
        return skin(points)

    a = field(0,0,0)
    _join(g,'lime',[ (x-s*.048,y,z) for x,y,z in a ],a)
    for profile in ((.079,.024,0), (.083,.020,.001), (.091,.014,.011), (.095,.010,.012)):
        b = field(*profile)
        _join(g,'lime',a,b)
        a = b
    g.face('lime',a)
    lettering.wordmark(g,s)
    for z in (.981,2.025):
        pin(z,_height(z)-.133)

    skirt = skin([world(z,y) for z,y in ((.794,1.263),(seam(1.263)-.004,1.263),
                                         (seam(1.488)-.004,1.488),(.794,1.488))])
    _join(g,'lime',[(x-s*.042,y,z) for x,y,z in skirt],skirt)
    g.face('lime',skirt)

    # Punched vents with a rolled edge, a dark throat and inset cooling fins.
    # Work in three tapered bays to keep the six openings parallel to the nose.
    for lower in (False,True):
        low, high = (1.263,1.488) if lower else (1.488,1.986)
        def vent(u, v, depth=0):
            y = low+v
            rear, front = seam(y)+.003, 2.492+_rake(y)
            z = rear + (front-rear)*u/.270
            if not lower:
                y += v/(high-low)*(_height(z)-.096-high)
            return world(z,y,depth)

        def outline(l,r,b,t,radius,d):
            return skin([vent(u,v,d) for u,v in _rect(l,r,b,t,radius,3)])

        perimeter = outline(0,.270,0,high-low,0,0)
        _join(g,'lime',[(x-s*.040,y,z) for x,y,z in perimeter],perimeter)
        for i in range(3):
            mid = .075 + .060*i
            a = outline(mid-.030 if i else 0, mid+.030 if i<2 else .270, 0, high-low,0,0)
            bottom, top = (.073,.191) if lower else (.056,.432)
            for mat,w,d,r in [('lime',.025,0,.009), ('lime',.020,.005,.006),
                              ('grey',.020,.019,.006), ('black',.020,.025,.006)]:
                b = outline(mid-w,mid+w,bottom+.025-w,top-.025+w,r,d)
                _join(g,mat,a,b)
                a = b
            g.face('black',a)
            for j in range(3 if lower else 12):
                v = bottom+.023+j*.030
                g.face('grey',skin([vent(mid+u,v+dy,.019+dy)
                                    for u,dy in ((-.020,0),(.020,0),(.020,.004),(-.020,.004))]))
        pin(2.374+_rake(low), low+.031 if lower else high-.034)


def _nose(g):
    # The sloping surround rolls over into the lid. Both returns are
    # continuous around the corners, including the inner grille reveal.
    def front(x,y,z):
        return (x,y,z+_rake(y))

    def outline(w,lo,hi,r,z):
        return [front(x,y,z) for x,y in _rect(-w,w,lo,hi,r,6)]

    a = outline(.455,1.261,2.071,.045,2.493)
    for section in ((.464,1.256,2.079,.050,2.501), (.464,1.256,2.079,.050,2.593),
                    (.461,1.259,2.076,.047,2.607), (.454,1.266,2.069,.040,2.616),
                    (.442,1.278,2.057,.032,2.620), (.402,1.294,2.006,.028,2.620),
                    (.394,1.302,1.998,.020,2.616), (.390,1.306,1.994,.016,2.608),
                    (.390,1.306,1.994,.016,2.590)):
        b = outline(*section)
        _join(g,'grille',a,b)
        a = b

    # A single punched face with clipped octagonal holes. The radiator
    # lies behind the screen and covers the old upper lamp housings.
    g.face('black',outline(.420,1.267,2.025,.018,2.579))
    for i in range(-21,22):
        for j in range(-19,20):
            x, y = i*.0184, 1.650+j*.0184
            tile = [front(x+u,y+v,2.592) for u,v in _rect(-.0092,.0092,-.0092,.0092,0,1)]
            hole = [front(x+u,y+v,2.592) for u,v in _rect(-.0068,.0068,-.0068,.0068,.0028,1)]
            _join(g,'grey',tile,hole)

    # Opaque backing between the grille and the original combined lamp mesh.
    g.box('black',(0,1.349,2.551),(.823,.195,.017),.006)
    g.box('black',(0,1.246,2.523),(.912,.043,.144),.009)


def _lamps(g):
    g.part('Fahrlicht')
    for s in (-1,1):
        cx,cy=s*.596,1.143
        def border(width,height,r,z):
            return [(cx+x,cy+y,z+.065) for x,y in _rect(-width/2,width/2,-height/2,height/2,r)]
        # Bracket extends from the lower frame. Rubber seal surrounds the
        # prismatic lens. Keep the centre clear for the front linkage.
        g.box('grey',(s*.490,cy,2.384),(.288,.084,.122),.009)
        g.box('black',(s*.596,cy+.080,2.417),(.098,.036,.088),.006)
        g.rod('steel',(s*.596,cy+.097,2.417),(s*.596,cy+.109,2.417),.016,6)
        a=border(.158,.122,.021,2.322)
        g.face('black',a[::-1])
        for mat,w,h,r,z in [('black',.207,.167,.022,2.364),('black',.207,.167,.022,2.479),
                            ('grey',.204,.164,.021,2.488),('rubber',.187,.147,.020,2.493),
                            ('rubber',.178,.138,.016,2.494),('silver',.171,.131,.015,2.499),
                            ('lamp',.163,.123,.012,2.502)]:
            b=border(w,h,r,z)
            _join(g,mat,a,b)
            a=b
        # The lit surface is separately switched by the LS25 light states.
        g.face('litLens',border(.162,.122,.012,2.505))

def build(g):
    g.part('Motorhaube')
    _bonnet(g)
    for side in (-1, 1):
        _side(g, side)
    _nose(g)
    _lamps(g)

    # Fit the original silver knot and its three mounting studs to the
    # raked grille without changing the interleaved relief.
    class Mount:
        part = g.part

        @staticmethod
        def face(mat, points):
            g.face(mat, [(x,y,z-.014+_rake(y)) for x,y,z in points])

        @staticmethod
        def rod(mat, a, b, radius, sides):
            x,y,z = a
            g.rod(mat,(x,y,2.577+_rake(y)),(x,y,b[2]-.014+_rake(y)),radius,sides)

    emblem.badge(Mount(), center_y=1.690, factor=.70)
