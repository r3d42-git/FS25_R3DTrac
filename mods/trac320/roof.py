"""Fixed equipment on the cab roof. +Z points towards the bonnet."""
from hood import _rect


def split_headliner(g):
    """Replace the flat soffit with a weathered rim and a dry cabin face."""
    g.part('Kabine')
    panel = g.parts[g.current, 'black']
    bottom = [tri for tri in panel if tri[3].y < -.9999 and
              all(abs(p.y - 2.917) < 1e-5 for p in tri[:3])]
    assert len(bottom) == 2, 'Unexpected roof underside'
    corners = {tuple(p) for tri in bottom for p in tri[:3]}
    assert len(corners) == 4
    for tri in bottom:
        panel.remove(tri)
    # Keep the original bevel vertices. Mitred corners avoid T-junctions
    # and the opening follows the side, rear and front window frames.
    outer = sorted(corners, key=lambda p: (p[2] > 0, -p[0] if p[2] > 0 else p[0]))
    y = outer[0][1]
    inner = [(-.86,y,-.797), (.86,y,-.797), (.86,y,.760), (-.86,y,.760)]
    for i in range(4):
        g.face('black', [outer[i-1], outer[i], inner[i], inner[i-1]])
    g.part('Dachhimmel')
    # Clear the sloping rear speaker grilles, staying 6 mm below the
    # bottom of the next painted sheet even at the deepest point.
    for w,h,rear,front in [(.59,y,-.727,-.255),(.48,2.958,-.658,-.406)]:
        ring=[(-w,h,rear),(w,h,rear),(w,h,front),(-w,h,front)]
        for i in range(4):
            g.face('black',[inner[i-1],inner[i],ring[i],ring[i-1]])
        inner=ring
    g.face('black',inner)


def _shell(g, mat, z, profile):
    """Loft rounded rectangles (height, width, depth, corner radius)."""
    previous = None
    for y, w, d, radius in profile:
        ring = [(x, y, z + dz) for x, dz in _rect(-w/2, w/2, -d/2, d/2, radius, 6)]
        if previous is None:
            g.face(mat, ring)
        else:
            for i in range(len(ring)):
                g.face(mat, (previous[i-1], ring[i-1], ring[i], previous[i]))
        previous = ring
    g.face(mat, previous[::-1])


def _hatch(g):
    g.part('Dachluke')
    z = -.152
    _shell(g, 'rubber', z, [(3.075, .812, .654, .119),
                            (3.083, .812, .654, .119),
                            (3.099, .790, .632, .110)])
    # Roll the lip under the cover, then press a raised frame into the top.
    _shell(g, 'ivory', z, [(3.098, .820, .660, .124),
                           (3.104, .840, .680, .134),
                           (3.118, .840, .680, .134),
                           (3.128, .832, .672, .130),
                           (3.134, .808, .648, .118),
                           (3.136, .756, .596, .100),
                           (3.136, .524, .358, .044),
                           (3.149, .500, .334, .032),
                           (3.149, .432, .266, .029),
                           (3.138, .410, .244, .018)])
    for side in (-1, 1):
        for offset in (-.047, .047):
            g.box('ivory', (offset, 3.139, z+side*.208), (.032, .012, .080), .005)
        x = side*.263
        g.box('grey', (x, 3.084, z-.362), (.098, .017, .080), .005)
        g.rod('steel', (x-.054, 3.100, z-.347), (x+.054, 3.100, z-.347), .012, 10)
        g.rod('grey', (x-.030, 3.100, z-.347), (x+.030, 3.100, z-.347), .015, 12)
        for dx in (-.031, .031):
            g.rod('steel', (x+dx, 3.092, z-.384), (x+dx, 3.098, z-.384), .007, 6)


def _receiver(g):
    g.part('GPS')
    z = .646
    g.rod('rubber', (0, 3.075, z), (0, 3.098, z), .089, 24)
    _shell(g, 'grey', z, [(3.097, .226, .174, .068),
                          (3.120, .296, .232, .089),
                          (3.137, .296, .232, .089)])
    _shell(g, 'black', z, [(3.136, .299, .235, .090),
                           (3.145, .299, .235, .090)])
    _shell(g, 'ivory', z, [(3.144, .296, .232, .089),
                           (3.157, .294, .230, .088),
                           (3.171, .280, .216, .081),
                           (3.182, .244, .180, .066),
                           (3.188, .166, .114, .044)])
    # Indicator window on the trailing face and a short sealed roof feed.
    g.box('black', (0, 3.129, .529), (.078, .013, .006), .002)
    g.box('lime', (0, 3.129, .525), (.034, .005, .003), .001)
    g.rod('rubber', (0, 3.112, .550), (0, 3.112, .500), .010)
    g.rod('rubber', (0, 3.112, .500), (0, 3.089, .481), .010)
    g.rod('rubber', (0, 3.075, .481), (0, 3.095, .481), .019)


def _aerial(g):
    g.part('Antenne')
    x = .776
    g.rod('rubber', (x, 3.075, .425), (x, 3.091, .425), .026, 16)
    g.rod('steel', (x, 3.090, .425), (x, 3.102, .425), .019, 6)
    g.rod('black', (x-.015, 3.109, .425), (x+.015, 3.109, .425), .015)
    g.rod('steel', (x-.017, 3.109, .425), (x+.017, 3.109, .425), .007, 8)
    def point(t):
        return x, 3.109+.232*t, .425-.398*t
    g.rod('rubber', point(0), point(.16), .010, 10)
    g.rod('black', point(.16), point(.53), .006, 8)
    g.rod('black', point(.53), point(1), .0045, 8)
    g.rod('rubber', point(1), point(1.025), .006, 8)


def build(g):
    _hatch(g)
    _receiver(g)
    _aerial(g)
