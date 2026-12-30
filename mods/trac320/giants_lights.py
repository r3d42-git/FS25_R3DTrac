"""Lighting for the R3D-trac body. Coordinates in metres, angles in degrees."""
from math import cos, radians, sin
from xml.etree import ElementTree as ET

import flashers


TEXTS = [
    ('configuration_beacons', 'RUL', 'Rotating beacons'),
    ('configuration_nobeacon', 'Ohne RUL', 'No beacons'),
    ('configuration_Beacon1', 'Niedrige RUL', 'Low-profile beacons'),
    ('configuration_Beacon2', 'Niedrige RUL 2', 'Low-profile beacons 2'),
    ('configuration_Beacon3', 'Hohe RUL', 'Tall beacons'),
    ('configuration_strobes', 'LED-Blitzleuchten', 'LED strobes'),
    ('configuration_side', 'Kotflügel', 'Fenders'),
    ('configuration_grill', 'Kühlergrill', 'Grille'),
    ('configuration_both', 'Beide', 'Both'),
    ('configuration_valueWheelFloatation', 'Flotationsreifen', 'Flotation tyres'),
]

SIDES = ('Left', 'Right')
BEACONS = [(f'beaconLight{side}{suffix}', model, choice)
           for suffix, model, choice in (('', '10', 2), ('1', '09', 1), ('2', '02', 3))
           for side in SIDES]
STROBES = [f'beaconStrobe{i}' for i in range(1, len(flashers.MOUNTS)+1)]
ASSETS = '$data/shared/assets/'


def _group(parent, number, name, **attrs):
    return ET.SubElement(parent, 'TransformGroup', name=name, nodeId=str(number), **attrs)


def _mounts(lights):
    shared = _group(lights, 26, 'sharedLights')
    for i, side in enumerate(SIDES):
        sign = '-' if i else ''
        _group(shared, 27+i, 'plateNumberLightBack'+side, translation=sign+'0.293 3.081 -0.903',
               rotation='-90 0 -90' if i else '90 180 -90')
    for i, (name, _, _) in enumerate(BEACONS):
        sign = '-' if i % 2 else ''
        _group(shared, 29+i, name, translation=sign+'0.675 3.081 -0.449')
    for i, side in enumerate(SIDES):
        sign = '-' if i else ''
        _group(shared, 35+i, 'worklightWing'+side, translation=sign+'0.753 1.829 -1.977',
               rotation='-30 0 0')
    for i, side in enumerate(SIDES):
        sign = '-' if i else ''
        _group(shared, 37+i, 'worklightLower'+side, translation=sign+'0.99 1.919 0.828',
               rotation='180 180 0')
    strobes = _group(_group(lights, 39, 'staticLights'), 73, 'strobes')
    for i, (name, mount) in enumerate(zip(STROBES, flashers.MOUNTS, strict=True)):
        x, y, z, angle, _ = mount
        mount = _group(strobes, 74 + 3*i, name, translation=f'{x} {y} {z}', rotation=angle)
        # Preserve the shared lens's aim and pulse. Limit overlapping pools of
        # amber light by reducing the linear RGB to 30% and the reach to 60%.
        spot = _spot(mount, 75 + 3*i, name+'Spot', '0 0.02 0', '30 0 0', 4.8, 100, 12,
                     color='0.3 0.126925 0')
        spot.set('visibility', 'false')


def _spot(parent, number, name, position, angle, reach, cone, falloff=2, color='0.85 0.85 1'):
    light = ET.SubElement(parent, 'Light', name=name, nodeId=str(number), type='spot',
                          translation=position, range=str(reach), coneAngle=str(cone),
                          dropOff=str(falloff), color=color, clipDistance='75',
                          emitDiffuse='true', emitSpecular='true')
    if angle:
        light.set('rotation', angle)
    return light


def _pair(parent, number, name, position, angle, reach, cone, falloff=2, color='0.85 0.85 1'):
    # Lights switches the pair through its first spot. The other sits across
    # the chassis, on the same local X axis even when the beam is pitched.
    left = _spot(parent, number, name, position, angle, reach, cone, falloff, color)
    distance = -2 * float(position.split()[0])
    _spot(left, number+1, name+'1', f'{distance:g} 0 0', None, reach, cone, falloff, color)
    return left


def _worklights(high):
    # Inner and outer beams share the housing centres. Rear spotlights face
    # local -Z, so a positive pitch points down without a half turn.
    def flood(number, name, position, pitch, spread):
        left = _pair(high, number, name, position, f'{pitch} 0 0', 25, 90)
        right = left[0].get('translation')
        for i, (offset, yaw) in enumerate(((right, spread), ('0 0 0', -spread)), 2):
            _spot(left, number+i, name+str(i), offset, f'0 {yaw} 0', 25, 90)
        return left

    lower = flood(105, 'worklightBottomHigh', '0.99 1.919 0.955', -165, 30)
    # The downward pair illuminates the immediate area in front of the wheels.
    for i, offset in enumerate((lower[0].get('translation'), '0 0 0'), 4):
        _spot(lower, 105+i, 'worklightBottomHigh'+str(i), offset, '26 0 0', 25, 90)

    flood(111, 'worklightTopHigh', '0.580 2.906 0.955', -168, 30)
    rear = flood(115, 'worklightBackTopHigh', '0.670 2.898 -0.955', -12, 45)
    # Transform the rear fender lamps from chassis space into the pitched roof pair.
    angle = radians(-12)
    dy, dz = 1.829 - 2.898, -2.070 + .955
    y, z = dy*cos(angle) + dz*sin(angle), -dy*sin(angle) + dz*cos(angle)
    for i, x in enumerate((-.753, .753), 4):
        _spot(rear, 115+i, 'worklightBackTopHigh'+str(i),
              f'{x-.670:.3f} {y:.6f} {z:.6f}', '-8 0 0', 25, 90)


def scene(chassis):
    """Append the lamp assembly. Accessory pads and low-detail indicators follow in the build."""
    lights = _group(chassis, 25, 'lights')
    _mounts(lights)
    profiles = _group(lights, 92, 'defaultLights')
    low = _group(profiles, 93, 'low')
    _spot(low, 94, 'worklightBackLow', '0 2.898 -0.955', '-30 0 0', 20, 130, color='1 1 1')
    _spot(low, 95, 'worklightFrontLow', '0 2.906 0.955', '-150 0 0', 20, 130, color='1 1 1')
    _spot(low, 96, 'highBeamLow', '0 1.143 2.608', '-170 0 0', 30, 70)
    _spot(low, 97, 'frontLightLow', '0 1.143 2.608', '-165 0 0', 20, 80, 3)

    high = _group(profiles, 98, 'high')
    _pair(high, 99, 'frontLightHighBottom', '0.596 1.143 2.608', '-165 0 0', 25, 70, 3)
    _pair(high, 101, 'frontLightHighTop', '0.997 2.108 0.930', '-165 0 0', 25, 70, 3)
    _pair(high, 103, 'highBeamHighBottom', '0.596 1.143 2.608', '-170 0 0', 60, 30, 2.5)
    _worklights(high)
    plate = _spot(high, 121, 'numberPlateLight', '0.29574 3.079135 -0.907265',
                  '0 90 0', .5, 150)
    _spot(plate, 122, 'numberPlateLight1', '0 0 -0.59148', '0 180 0', .5, 150)
    _pair(high, 124, 'backLightsHigh', '0.89 1.677 -2.175', None, 2.5, 130, color='0.5 0 0')
    for i, (name, position, angle) in enumerate((
        ('LeftFront', '1.217 2.112 0.991', '-156 16 0'),
        ('RightFront', '-1.217 2.112 0.991', '-156 -16 0'),
        ('RightBack', '-1.12 1.677 -2.175', '-24 16 0'),
        ('LeftBack', '1.12 1.677 -2.175', '-24 -16 0'),
    ), 126):
        _spot(high, i, 'turnLight'+name, position, angle, 5.5, 125, color='1 0.29 0.012')
    return lights


def _choices(root, design, title, labels, nodes, prices, active):
    prefix = '$l10n_configuration_'
    options = ET.SubElement(root, design+'Configurations', title=prefix+title)
    for choice, (key, price) in enumerate(zip(labels, prices, strict=True)):
        option = ET.SubElement(options, design+'Configuration', name=prefix+key, price=str(price))
        for index, name in enumerate(nodes):
            ET.SubElement(option, 'objectChange', node=name,
                          visibilityActive=str(active(choice, index)).lower())


def _dashboards(lights):
    displays = ET.SubElement(lights, 'dashboards')
    for name, mode, intensity in (('SteeringScale', '0', '0.1'), ('SignalWorkFront', '2', '1'),
                                  ('SignalWorkRear', '1', '1'), ('SignalBeacon', None, '0.5')):
        item = ET.SubElement(displays, 'dashboard', displayType='EMITTER', node='r3d'+name,
                             valueType='lightState' if mode else 'beaconLight', groups='MOTOR_ACTIVE',
                             intensity=intensity, inactiveIntensity='0.1')
        if mode:
            item.set('lightTypes', mode)
    for key in ('Hazard', *SIDES):
        ET.SubElement(displays, 'dashboard', displayType='EMITTER', node='r3dSignal'+key,
                      valueType='turnLight'+key, baseColor='SHARED_BLACK4', intensity='0.5')
    for key, mode in (('Road', '0'), ('Beam', '3')):
        ET.SubElement(displays, 'dashboard', displayType='EMITTER', node='r3dSignal'+key,
                      valueType='lightState', lightTypes=mode, idleValue='-1', intensity='0.5')
    ET.SubElement(displays, 'dashboard', displayType='ROT', node='indicator', valueType='turnLight',
                  groups='MOTOR_ACTIVE', minRot='0 0 -10', maxRot='0 0 10',
                  doInterpolation='true', interpolationSpeed='0.01')


def create(root):
    """Create accessory choices and light controls before installing the emissive meshes."""
    _choices(root, 'design', 'beacons', ('nobeacon', 'Beacon1', 'Beacon2', 'Beacon3'),
             [name for name, _, _ in BEACONS], (0, 150, 150, 150),
             lambda choice, index: choice == BEACONS[index][2])
    _choices(root, 'design2', 'strobes', ('valueNo', 'side', 'grill', 'both'), STROBES,
             (0, 50, 50, 100), lambda choice, index: bool(choice & (2 if index in (2, 3) else 1)))

    lights = ET.SubElement(root, 'lights')
    states = ET.SubElement(lights, 'states')
    for mode in ('0', '0 1', '0 1 2'):
        ET.SubElement(states, 'state', lightTypes=mode)
    for side in SIDES:
        ET.SubElement(lights, 'sharedLight', linkNode='plateNumberLightBack'+side,
                      filename=ASSETS+'lights/lizard/plateNumberLight01.xml')
    for mount, rotation in (('Wing', '-20 180 0'), ('Lower', '-10 0 0')):
        for side in SIDES:
            lamp = ET.SubElement(lights, 'sharedLight', linkNode='worklight'+mount+side,
                                 filename=ASSETS+'lights/hella/hellaWorkingLight01.xml')
            if mount == 'Lower':
                lamp.set('lightTypes', '2')
            ET.SubElement(lamp, 'rotationNode', name='rotationNode1', rotation=rotation)

    real = ET.SubElement(lights, 'realLights')
    low = ET.SubElement(real, 'low')
    high = ET.SubElement(real, 'high')
    for profile, names in ((low, ('frontLightLow',)), (high, ('frontLightHighBottom', 'frontLightHighTop'))):
        for name in names:
            lamp = ET.SubElement(profile, 'light', node=name, lightTypes='0', excludedLightTypes='2 3')
            if name.endswith('Bottom'):
                lamp.set('isBottomLight', 'true')
    for profile, groups in (
        (low, ((), ('worklightBackLow',), ('worklightFrontLow',), ('highBeamLow',))),
        (high, (('numberPlateLight', 'backLightsHigh'), ('worklightBackTopHigh',),
                ('worklightBottomHigh', 'worklightTopHigh'), ('highBeamHighBottom',))),
    ):
        for mode, names in enumerate(groups):
            for name in names:
                ET.SubElement(profile, 'light', node=name, lightTypes=str(mode))
    ET.SubElement(high, 'brakeLight', node='backLightsHigh')
    for end in ('Front', 'Back'):
        for side in SIDES:
            ET.SubElement(high, 'turnLight'+side, node='turnLight'+side+end)

    beacon_lights = ET.SubElement(lights, 'beaconLights')
    for name, model, _ in BEACONS:
        ET.SubElement(beacon_lights, 'beaconLight', node=name,
                      filename=ASSETS+'beaconLights/lizard/beaconLight'+model+'.xml')
    for name in STROBES:
        ET.SubElement(beacon_lights, 'beaconLight', node=name, filename=flashers.LIGHT,
                      realLight=name+'Spot')
    _dashboards(lights)
