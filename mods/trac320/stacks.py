"""Fixed bonnet-mounted exhaust and intake, metres in GIANTS axes."""
import math


_X = .190
_EXHAUST = 1.750
_INTAKE = 1.370
_BEND_Y = 2.983
_RADIUS = .123
_ANGLE = math.radians(60)
_SIDES = 32


def _bend(angle, extension=0):
    return (_X, _BEND_Y + _RADIUS * math.sin(angle) + extension * math.cos(angle),
            _EXHAUST + _RADIUS * (1 - math.cos(angle)) + extension * math.sin(angle))


OUTLET = _bend(_ANGLE, .026)


def _ring(center, radius, angle=0):
    x, y, z = center
    points = []
    for i in range(_SIDES):
        t = math.tau * i / _SIDES
        offset = radius * math.sin(t)
        points.append((x + radius * math.cos(t), y + offset * math.sin(angle),
                       z - offset * math.cos(angle)))
    return points


def _join(g, mat, a, b):
    for i in range(_SIDES):
        g.face(mat, [a[i - 1], a[i], b[i], b[i - 1]])


def _turn(g, mat, z, profile):
    loops = [_ring((_X, y, z), radius) for y, radius in profile]
    g.face(mat, loops[0][::-1])
    for a, b in zip(loops, loops[1:]):
        _join(g, mat, a, b)
    g.face(mat, loops[-1])


def _tail(g):
    # Sweep both walls through the elbow, leaving the rolled lip open.
    path = [((_X, 2.802, _EXHAUST), 0)]
    for i in range(13):
        angle = _ANGLE * i / 12
        path.append((_bend(angle), angle))
    path.append((OUTLET, _ANGLE))
    loops = [_ring(c, .042, a) for c, a in path]
    loops.append(_ring(_bend(_ANGLE, .027), .040, _ANGLE))
    loops.extend(_ring(c, .038, a) for c, a in reversed(path))
    for a, b in zip(loops, loops[1:]):
        _join(g, 'black', a, b)


def build(g):
    g.part('Abgas')
    z = _EXHAUST
    _turn(g, 'rubber', z, [(2.093, .064), (2.114, .064), (2.118, .057)])
    _turn(g, 'black', z, [
        (2.101, .045), (2.158, .045), (2.162, .101),
        (2.165, .110), (2.174, .110), (2.177, .106),
        (2.791, .106), (2.794, .110), (2.803, .110),
        (2.806, .102), (2.809, .048), (2.813, .045),
    ])
    _tail(g)

    g.part('Ansaugung')
    z = _INTAKE
    _turn(g, 'rubber', z, [(2.108, .069), (2.125, .069), (2.130, .061)])
    _turn(g, 'black', z, [
        (2.116, .057), (2.783, .057), (2.791, .060),
        (2.841, .060), (2.844, .088), (2.850, .095),
        (2.866, .095), (2.870, .118), (2.880, .120),
    ])
    _turn(g, 'steel', z, [(2.803, .062), (2.816, .062)])
    g.box('steel', (_X + .062, 2.809, z), (.012, .015, .032), .003)
    _turn(g, 'silver', z, [
        (2.878, .118), (2.882, .122), (2.946, .124), (2.950, .122),
    ])
    _turn(g, 'rubber', z, [
        (2.949, .125), (2.955, .125), (2.956, .122),
        (2.972, .116), (2.981, .103), (2.990, .063), (2.993, .018),
    ])
    # Wing nut on the shallow domed cover.
    g.rod('steel', (_X, 2.990, z), (_X, 3.005, z), .009, 6)
    for s in (-1, 1):
        g.rod('steel', (_X, 2.996, z), (_X, 3.005, z + s * .018), .005, 8)
