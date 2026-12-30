"""Companion seat on the fixed cab shelf, independent of the driver's suspension."""
import seat

# The old cushions and hinges are islands in both interior LODs (482, 483).
# Neither interior nor the passenger character/camera hierarchy may be hidden.
HIDDEN = []

_CENTER = .5453


class _Cover:
    """Place the driver's longitudinal pleats on the passenger cushion centre."""
    def __init__(self, geometry):
        self.geometry = geometry

    def face(self, material, points):
        # Follow the sloped outer rear pillar, including its coarser LOD.
        def place(x, y, z):
            inset = max(0, -z-.425) * max(0, (x-.125)/.100) * .54
            inset *= min(1, max(0, (2.16-y)/.086))
            return (_CENTER+x-inset, y, z)
        self.geometry.face(material, [place(*point) for point in points])


def build(g):
    g.part('Beifahrersitz', 332)
    cover = _Cover(g)
    # Pan on the original shelf. The character origin is at Y = 1.808783.
    g.box('black', (_CENTER, 1.7294, -.278), (.430, .039, .422), .017)
    seat._pad(cover, [
        (-.524, 1.774, .184, .29), (-.511, 1.792, .208, .58),
        (-.482, 1.804, .221, .74), (-.409, 1.806, .226, .78),
        (-.350, 1.805, .230, .79), (-.278, 1.804, .235, .78),
        (-.203, 1.807, .239, .81), (-.127, 1.811, .237, .83),
        (-.087, 1.810, .232, .81), (-.062, 1.803, .224, .71),
        (-.048, 1.790, .207, .52), (-.043, 1.773, .185, .23),
    ])
    # Taper before the driver's folding arm (outer edge X = .3105).
    seat._pad(cover, [
        (1.786, -.459, .169, .30), (1.803, -.444, .188, .60),
        (1.837, -.428, .199, .91), (1.883, -.417, .209, 1.11),
        (1.931, -.410, .216, 1.15), (1.974, -.414, .222, 1.13),
        (2.018, -.429, .221, 1.09), (2.067, -.451, .209, 1.03),
        (2.117, -.478, .193, .98), (2.163, -.502, .180, .93),
        (2.197, -.523, .169, .84), (2.214, -.540, .152, .59),
        (2.222, -.559, .132, .26),
    ], back=True)

    for side in (-1, 1):
        x = _CENTER + side*.207
        g.box('black', (x, 1.792, -.421), (.024, .142, .093), .010)
        g.rod('black', (x-side*.044, 1.858, -.420),
              (x+side*.013, 1.858, -.420), .041, 24)
        g.rod('rubber', (x+side*.012, 1.858, -.420),
              (x+side*.018, 1.858, -.420), .031, 24)
        g.rod('grey', (x+side*.017, 1.858, -.420),
              (x+side*.021, 1.858, -.420), .012, 16)
