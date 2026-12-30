"""Roof-mounted pendulum wipers on two upright panes. GIANTS units are metres."""
from typing import NamedTuple
from xml.etree import ElementTree as ET


class Wiper(NamedTuple):
    name: str
    node: int
    height: float
    glass: float      # outer surface, signed Z
    inner: float      # blade radii from shaft
    outer: float
    angle: int        # half stroke from vertical


FRONT = Wiper('Front', 277, 2.825, .765, .135, .668, 78)
BACK = Wiper('Heck', 487, 2.795, -.802, .111, .508, 76)


def build(g):
    # Close the centre opening between the two rear mullions. The old curved
    # centre pane and its fittings are retired together in simplify.py.
    g.part('Heckscheibe')
    g.box('glass', (0, 2.468, -.798), (1.078, .788, .008))
    for sign in (-1, 1):
        g.box('rubber', (sign*.534, 2.468, -.798), (.018, .788, .029), .005)
        g.box('rubber', (0, 2.468+sign*.389, -.798), (1.060, .018, .029), .005)
    for spec in (FRONT, BACK):
        _assembly(g, spec)


def _assembly(g, spec):
    # Model straight down. In fit() the parked angle is set on the same
    # spindle the rain animation drives. Positive depth always faces out.
    name, node, height, glass, inner, outer, _ = spec
    sign = 1 if glass > 0 else -1
    centre = (inner + outer)/2
    span = outer - inner

    def point(radius, depth, x=0):
        return x, height-radius, glass + sign*depth

    def block(material, radius, depth, width, length, thickness, bevel=.002):
        g.box(material, point(radius, depth), (width, length, thickness), bevel)

    g.part(name+'Antrieb')
    block('black', -.032, -.025, .108, .113, .057, .013)
    block('grey', -.032, -.055, .080, .084, .009, .004)
    g.rod('rubber', point(0, 0), point(0, .011), .022, 20)
    g.rod('steel', point(0, .010), point(0, .036), .010, 16)

    g.part(name+'wischer', node)
    g.rod('black', point(0, .033), point(0, .049), .018, 20)
    g.rod('steel', point(0, .048), point(0, .053), .009, 6)
    block('black', .053, .041, .023, .10, .016, .004)
    g.rod('steel', point(.093, .041, -.013), point(.093, .041, .013), .005)
    block('black', (centre+.091)/2, .041, .012, centre-.091, .009)
    block('grey', centre, .033, .018, .042, .023, .004)
    g.rod('steel', point(centre, .027, -.011), point(centre, .027, .011), .004)

    # Rubber lip, backing strip and twin articulated pressure bridges.
    g.part(name+'blatt', 279 if spec == FRONT else node)
    block('rubber', centre, .0045, .004, span, .008, .001)
    block('black', centre, .010, .013, span, .005)
    for direction in (-1, 1):
        joint = centre + direction*span*.26
        g.rod('black', point(centre, .027), point(joint, .019), .0045, 8)
        g.rod('grey', point(joint, .019, -.007), point(joint, .019, .007), .004, 10)
        for end in (-1, 1):
            foot = joint + end*span*.16
            g.rod('black', point(joint, .019), point(foot, .012), .003, 8)
            block('black', foot, .012, .015, .012, .008)


def fit(root, model):
    nodes = {int(n.get('nodeId')): n for n in model.find('Scene').iter() if 'nodeId' in n.attrib}
    for spec, carrier, key in ((FRONT, 276, 'wiperFront'), (BACK, 486, 'wiperBack')):
        # The donor tilts the shaft and twists the front blade to follow a
        # curved pane. Here the blade is rigidly coupled to a single Z axis.
        joint = (278, 279) if spec == FRONT else ()
        for i in (carrier, spec.node, *joint):
            for attr in ('translation', 'rotation'):
                nodes[i].attrib.pop(attr, None)
        nodes[carrier].set('translation', f'0 {spec.height} {spec.glass}')
        park = f'0 0 {-spec.angle}'
        nodes[spec.node].set('rotation', park)
        for part in ('wischer', 'blatt'):
            group = nodes[spec.node].find(f".//TransformGroup[@name='FW_{spec.name+part}']")
            group.attrib.pop('rotation', None)
            group.set('translation', f'0 {-spec.height} {-spec.glass}')

        animation = root.find(f"animations/animation[@name='{key}Animation']")
        for part in animation.findall('part'):
            animation.remove(part)
        duration = animation.find('sound').get('endTime')
        animation.insert(0, ET.Element('part', node=key, startTime='0.0', endTime=duration,
                                       startRot=park, endRot=f'0 0 {spec.angle}'))

    # Register the new plaque in the flat rear window frame after moving it.
    marker = nodes[486].find("TransformGroup[@name='FW_Notausstieg']")
    marker.attrib.pop('rotation', None)
    marker.set('translation', f'0 {-BACK.height} {-BACK.glass}')
