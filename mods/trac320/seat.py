"""Suspended driver's seat. The original flexible boot ends at Y = 1.721 m."""
import geometry

geometry.COLORS.update(seatHide=(.083, .050, .039), seatInset=(.096, .061, .050),
                       seatSeam=(.041, .023, .017), seatLever=(.045, .048, .050))


def _pad(g, stations, back=False):
    """Loft a padded cross section along the seat pan or up the backrest."""
    # The grooves are recessed into the cover. The rolls on either side of
    # the insert grow towards the hips and flatten out at the ends.
    profile = [(0, .003)]
    for seam in (.18, .53):
        profile.extend([(seam-.05, .002), (seam-.016, 0), (seam, -.003),
                        (seam+.016, 0), (seam+.05, .002), (seam+.17, .003)])
    profile.extend([(.76, .009), (.83, .019), (.89, .022), (.94, .019),
                    (.976, .012), (.993, .002), (1, -.012), (.994, -.064),
                    (.978, -.081), (.944, -.092), (.876, -.097)])
    profile = [(-x, h) for x, h in profile[:0:-1]] + profile

    def face(material, points):
        g.face(material, list(reversed(points)) if back else points)

    previous = None
    for t, surface, width, scale in stations:
        def point(x, h):
            depth = surface + h*scale
            return (x*width, t, depth) if back else (x*width, depth, t)

        ring = [point(x, h) for x, h in profile]
        for j, (x, _) in enumerate(profile):
            if previous is None:
                face('seatHide', [point(0, -.048), ring[j-1], ring[j]])
                continue
            mid = abs(x + profile[j-1][0]) / 2
            mat = 'seatHide'
            if j and mid < .70:
                mat = 'seatSeam' if min(abs(mid-.18), abs(mid-.53)) < .012 else 'seatInset'
            face(mat, [previous[j-1], ring[j-1], ring[j], previous[j]])
        previous = ring
    for j in range(len(ring)):
        face('seatHide', [point(0, -.048), ring[j], ring[j-1]])


def build(g):
    g.part('Fahrersitz', 285)
    # Rail plate follows the eccentric footprint of the original bellows.
    g.box('black', (-.050, 1.737, -.253), (.354, .035, .544), .014)
    for x in (-.187, .094):
        g.box('grey', (x, 1.774, -.236), (.044, .049, .480), .008)
    g.box('black', (0, 1.809, -.225), (.462, .047, .479), .018)
    g.box('rubber', (0, 1.847, -.219), (.477, .048, .459), .019)
    # Pedestal for the mechanical side console.
    g.box('black', (-.291, 1.834, -.322), (.205, .054, .112), .011)
    g.box('black', (-.363, 1.936, -.322), (.063, .1775, .110), .011)

    _pad(g, [(-.465, 1.910, .191, .22), (-.451, 1.931, .221, .65),
             (-.424, 1.950, .241, .93), (-.364, 1.957, .250, 1),
             (-.291, 1.954, .252, 1), (-.225, 1.958, .252, 1),
             (-.134, 1.971, .250, 1.08), (-.073, 1.975, .248, 1.12),
             (-.025, 1.971, .244, 1.05), (.002, 1.963, .234, .92),
             (.018, 1.949, .217, .68), (.026, 1.928, .190, .30)])
    _pad(g, [(1.908, -.404, .178, .25), (1.932, -.390, .205, .62),
             (1.974, -.375, .225, 1), (2.024, -.365, .240, 1.18),
             (2.068, -.364, .244, 1.27), (2.117, -.373, .241, 1.25),
             (2.171, -.392, .228, 1.16), (2.235, -.415, .209, 1.06),
             (2.276, -.429, .198, 1), (2.303, -.441, .187, .88),
             (2.317, -.455, .167, .63), (2.324, -.474, .146, .25)], back=True)

    # Left folding arm, hinge cover and reclining lever.
    g.rod('black', (.200, 1.912, -.400), (.273, 1.912, -.400), .061, 24)
    g.rod('rubber', (.272, 1.912, -.400), (.280, 1.912, -.400), .044, 24)
    g.rod('grey', (.280, 1.912, -.400), (.286, 1.912, -.400), .017, 16)
    g.box('seatLever', (.269, 1.864, -.432), (.044, .035, .093), .012, -.54)
    g.rod('black', (.217, 2.084, -.412), (.303, 2.084, -.412), .032, 20)
    g.rod('grey', (.302, 2.084, -.412), (.307, 2.084, -.412), .013)
    g.box('black', (.273, 2.091, -.257), (.055, .045, .338), .014, -.024)
    g.box('seatHide', (.273, 2.126, -.251), (.075, .035, .364), .015, -.024)
    g.box('seatLever', (.273, 2.096, -.084), (.053, .020, .034), .006)

    # Two short travel keys and two broad lift paddles on the accessible side.
    for z, length in ((-.032, .034), (-.075, .034), (-.167, .078), (-.258, .078)):
        g.box('black', (.239, 1.821, z), (.032, .049, length+.007), .006)
        g.box('seatLever', (.257, 1.821, z), (.022, .037, length), .005)
