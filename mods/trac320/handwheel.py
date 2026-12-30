"""Classic dished steering wheel on the original steeringWheel pivot."""
from math import cos, radians, sin, tau

import emblem


def build(g):
    g.part('Handrad', 147)
    # Node 146 rotates about X then Y. In the driver's view, right, up
    # and towards the driver correspond to local +X, -Z and +Y.
    tilt = radians(49.500999)
    s, c = sin(tilt), cos(tilt)

    def point(x, y, h):
        return (-x, 2.315 + s*y + c*h, .075 + c*y - s*h)

    def turn(mat, profile, segments=48, center=(0, 0)):
        # Radius / axial height, traced from the underside up to the face.
        def section(i):
            a = tau*i/segments
            return [point(center[0]+r*cos(a), center[1]+r*sin(a), h)
                    for r, h in profile]

        previous = section(0)
        for i in range(1, segments+1):
            current = section(i % segments)
            for j in range(1, len(profile)):
                g.face(mat, [previous[j-1], current[j-1], current[j], previous[j]])
            previous = current

    # Slightly oval moulded rim. The driver IK target sits inside the grip.
    grip = [(.185 + .015*cos(tau*i/16), -.011 + .016*sin(tau*i/16))
            for i in range(16)]
    turn('rubber', grip + grip[:1], 96)

    # Rounded, flat spokes with flared roots and a short fillet at the rim.
    for angle in (90, 205, 335):
        u, v = cos(radians(angle)), sin(radians(angle))
        previous = None
        for radius, width, height in ((.025, .014, -.028), (.050, .010, -.025),
                                      (.160, .008, -.013), (.171, .009, -.012),
                                      (.184, .015, -.011)):
            current = []
            for side in (1, -1):
                for i in range(7):
                    a = (i-3)*tau/12
                    t = side*(width-.005 + .005*cos(a))
                    current.append(point(u*radius-v*t, v*radius+u*t,
                                         height + side*.005*sin(a)))
            if previous:
                for j in range(len(current)):
                    g.face('black', [previous[j-1], previous[j], current[j], current[j-1]])
            previous = current

    turn('black', [(0, -.078), (.026, -.078), (.030, -.060), (.032, -.041),
                   (.035, -.037), (.035, -.019), (.032, -.016), (0, -.016)])
    turn('rubber', [(0, -.017), (.029, -.017), (.029, -.005), (.028, -.002),
                    (.025, 0), (0, 0)])

    # Reuse the grille knot, scaling its relief along with its outline.
    class HornBadge:
        def part(self, name):
            pass  # Keep the entire badge under the rotating Handrad node.

        def face(self, mat, points):
            g.face(mat, [point(x, y, .00095 + (z-2.628)*.1) for x, y, z in points])

        def rod(self, *args):
            pass  # Grille mounting pins are concealed by the horn button.

    emblem.badge(HornBadge(), 0, .1)

    a = radians(205)
    knob = (.181*cos(a), .181*sin(a))
    turn('black', [(0, -.014), (.019, -.014), (.019, .003), (.014, .009),
                   (.010, .010), (.010, .025), (0, .025)], 32, knob)
    turn('rubber', [(0, .020), (.015, .020), (.021, .025), (.024, .033),
                    (.024, .041), (.022, .047), (.017, .051), (.010, .053),
                    (0, .054)], 32, knob)
