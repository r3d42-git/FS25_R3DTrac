"""Build the R3D-trac mechanics from the GIANTS LS22 Fastrac 4220.

The five original joint slots stay flat until ballast_config.fit installs the
front choices and resolves the hose and PTO references to the selected nodes.
"""
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

import engines
import instruments
import paint
import selector
import sound
import wipers


def _wheels(wheels):
    # LS22 lists one file per wheel and brand. LS25 resolves dimensions against
    # a shared tyre catalogue, so keep one chassis and let variants inherit it.
    options = wheels.find('wheelConfigurations')
    original = {c.attrib['saveId']: c for c in options}
    families = {}
    for option in options:
        path = option.find('wheels/wheel').get('filename')
        if path:
            brand = option.attrib['brand']
            group = option.attrib['saveId'].removeprefix(brand + '_')
            families.setdefault(brand, {})[group] = Path(path).parent.name
    # Preserve the priority of tyre families when several sizes match.
    order = {'MITAS': ('DEFAULT', 'NARROW', 'BROAD'),
             'VREDESTEIN': ('BROAD', 'DEFAULT', 'NARROW')}
    options.clear()
    options.set('tireCategories', 'TRACTOR')
    for brand, groups in families.items():
        names = list(dict.fromkeys(groups[key] for key in order.get(brand, groups)))
        if brand == 'BKT':
            names.append('agrimaxTeris')
        elif brand == 'NOKIAN':
            names = ['tractorKing', *names, 'groundKing']
        ET.SubElement(options, 'tireCombination', brand=brand, names=' '.join(names))

    def dimension(key):
        path = original[key].find('wheels/wheel').attrib['filename']
        return Path(path).stem.removesuffix('_HS')

    def variant(key, name, price, **attrs):
        return ET.SubElement(options, 'wheelConfiguration', saveId=key, price=str(price),
                             name='$l10n_configuration_value' + name,
                             numDynamicConfigurations='1', **attrs)

    base = original['TRELLEBORG_DEFAULT']
    base.attrib.pop('brand')
    base.attrib.update(saveId='DEFAULT', numDynamicConfigurations='1')
    options.append(base)
    for wheel in base.findall('wheels/wheel'):
        physics = wheel.find('physics')
        front = physics.get('driveNode').startswith('wheelFront')
        wheel.set('dimensions', Path(wheel.attrib.pop('filename')).stem.removesuffix('_HS'))
        wheel.set('rimOffset', '0.042' if front else '0.04')
        physics.attrib.update(forcePointRatio='0.3', damperCompressionHighSpeed='5.4',
                              damperRelaxationHighSpeed='21')
        if front:
            physics.attrib.pop('frictionScale')
            physics.attrib.update(damper='38', yOffset='0.02', transRatio='1',
                                  repr=physics.get('repr').replace('axis', 'axisFront'))
            # The R3D aprons are bolted to the cab, independent of steering.
            wheel.remove(wheel.find('fender'))
        else:
            physics.attrib.update(damper='40', yOffset='0.04', suspTravel='0.25')

    def single(option, dimensions, offset, **attrs):
        axle_set = ET.SubElement(option, 'wheels', baseConfig='DEFAULT', **attrs)
        for _ in range(4):
            ET.SubElement(axle_set, 'wheel', dimensions=dimensions, rimOffset=offset)

    broad = ' '.join(dimension(key) for key in ('TRELLEBORG_BROAD', 'MICHELIN_BROAD'))
    for key, name, cost, sizes, width in (
        ('BROAD', 'WheelBroad', 2000, broad, '1.35'),
        ('BROAD_FLOAT', 'WheelFloatation', 7000, '710_60R30', '1.4'),
    ):
        option = variant(key, name, cost)
        single(option, sizes, '0.063', ackermannSteeringIndex='2')
        for index in ('1', '2'):
            ET.SubElement(option, 'foliageBendingModifier', index=index, minX='-'+width, maxX=width)

    single(variant('NARROW', 'WheelNarrow', 1000), dimension('TRELLEBORG_NARROW'),
           '0.059', isCareWheelConfiguration='true')
    connector = original['TRELLEBORG_TWIN_ALL'].find('wheels/wheel/additionalWheel/connector')
    for key, name, price, parent, steering, first_dual in (
        ('TWIN_BACK_NARROW', 'TwinWheelsBackNarrow', 3000, 'NARROW', None, 2),
        ('TWIN_ALL_NARROW', 'TwinWheelsNarrow', 6000, 'NARROW', '2', 0),
        ('TWIN_BACK', 'TwinWheelsBack', 5000, 'DEFAULT', '3', 2),
        ('TWIN_ALL', 'TwinWheelsAll', 8000, 'DEFAULT', '3', 0),
    ):
        axle_set = ET.SubElement(variant(key, name, price), 'wheels', baseConfig=parent)
        if steering:
            axle_set.set('ackermannSteeringIndex', steering)
        for i in range(4):
            wheel = ET.SubElement(axle_set, 'wheel')
            if i >= first_dual:
                dual = ET.SubElement(wheel, 'additionalWheel', configId='dual',
                                     offset='0.25' if parent == 'NARROW' else '0.05')
                dual.append(deepcopy(connector))

    single(variant('COMMUNAL', 'WheelCommunal', 1000, tireCategories='TRACTOR_COMMUNAL'),
           dimension('NOKIAN_COMMUNAL'), '0.071')
    wheels.remove(wheels.find('rimColor'))
    hubs = wheels.find('hubs')
    hubs[:] = hubs.findall('hub')
    ET.SubElement(wheels, 'rimMaterial', materialTemplateName='MERCEDES_TRAC_SILBERDISTEL_BRIGHT')


def _hitches(root):
    rear, front, *_ = root.findall('attacherJoints/attacherJoint')
    for hitch, category, link in ((rear, '1 3', 'HO_140_750'), (front, '2', 'SO_65_560')):
        top = hitch.find('topArm')
        top.attrib.pop('color')
        top.attrib.update(filename=f'$data/shared/assets/upperLinks/walterscheid{link}.xml',
                          materialTemplateName='SHARED_BLACK4', materialTemplateName2='silverScratched',
                          useBrandDecal='false', useMountArm='false')
        bottom = hitch.find('bottomArm')
        bottom.attrib.update(translationNode=bottom.get('rotationNode') + 'Trans',
                             categoryRange=category)
    rear.find('rotationNode').attrib.update(lowerRotation='-20.5 0 0', upperRotation='31 0 0')
    lower = rear.find('bottomArm')
    lower.attrib.update(defaultCategory='2', startRotation='-15 0 0')
    for side in ('Left', 'Right'):
        node = lower.get('rotationNode') + side
        ET.SubElement(lower, 'arm' + side, node=node, referenceNode=node + 'Ref')
    front.set('useTopLights', 'false')
    for link in front.findall('objectChange'):
        link.set('rotationInactive', '-63 0 0')
    for target in root.findall('connectionHoses/target'):
        if target.get('node') in ('hydraulicIn06', 'hydraulicOut06'):
            target.find('objectChange').attrib.update(rotationActive='0 0 0', rotationInactive='-90 0 0')


def _linkage(cylindered):
    # The lift shaft drives a central ram and separate left and right rod ends.
    shaft = 'attacherJointBackArmMain'
    cylindered.find("movingTools/movingTool/dependentPart[@node='mainArm']").set('node', shaft)
    parts = cylindered.find('movingParts')
    by_node = {p.get('node'): p for p in parts}
    for key, part in by_node.items():
        if key.startswith(('stabilizerBack', 'stabilizerTopBack')):
            part.set('node', key.replace('stabilizer', 'stabiliser'))
    pivot = by_node['mainArm']
    pivot.attrib.update(node=shaft, limitedAxis='1', referencePoint=shaft+'Ref',
                        referenceFrame=shaft+'RefFrame', localReferencePoint=shaft+'LocalRef')
    pivot.find('dependentPart').set('node', 'mainArmHyd')
    split = by_node['mainArmPart']
    parts.remove(split)
    pivot.extend(child for child in split if child.get('node') != 'mainArmHydraulic')
    ram = by_node['mainArmHydraulic']
    parts.remove(ram)
    ram.attrib.update(node='mainArmHyd', isActiveDirty='true', maxUpdateDistance='10')
    ram.find('translatingPart').set('node', 'mainArmHydPunch')
    offset = list(parts).index(pivot) + 1
    parts.insert(offset, ram)
    for index, side in enumerate(('Left', 'Right'), 1):
        arm = shaft + 'Part' + side
        ET.SubElement(pivot, 'dependentPart', node=arm)
        parts.insert(offset + index, ET.Element('movingPart', node=arm,
                                               referenceFrame=arm+'Ref', referencePoint=arm+'Ref'))


def _seating(cab):
    cab.find('enterReferenceNode').set('node', 'mainComponent')
    outdoor, indoor = cab.findall('cameras/camera')
    outdoor.attrib.update(node='outdoorCamera', useMirror='true')
    indoor.set('node', 'indoorCamera')
    driver = cab.find('characterNode')
    driver.attrib.pop('spineRotation')
    driver.find("target[@ikChain='rightArm']").set('targetNode', 'r3dRightGrip')
    cab.remove(cab.find('dashboards'))
    mirrors = cab.find('mirrors')
    mirrors[:] = [m for m in mirrors if m.get('node') not in ('decalMirrorLeft', 'decalMirrorRight')]

    seats = ET.Element('passengerSeats')
    cab.insert(list(cab).index(mirrors), seats)
    seat = ET.SubElement(seats, 'passengerSeat', node='passengerSeat01',
                         exitPoint='exitPointPassenger', outdoorCameraIndex='1')
    camera = deepcopy(indoor)
    for attr in ('shadowFocusBox', 'suspensionNodeIndex'):
        camera.attrib.pop(attr)
    camera.attrib.update(node='passengerSeatCamera1', positionSmoothingParameter='0')
    seat.append(camera)
    passenger = ET.SubElement(seat, 'characterNode', node='passengerSeat01Skin', cameraMinDistance='0.5')
    for limb in ('Arm', 'Foot'):
        for side in ('left', 'right'):
            ref = 'passengerSeat01Player' + side.title() + ('Hand' if limb == 'Arm' else limb)
            target = ET.SubElement(passenger, 'target', ikChain=side+limb, targetNode=ref)
            if limb == 'Arm':
                target.set('poseId', 'flatFingers')


def _motors(motorized):
    configs = motorized.find('motorConfigurations')
    template, = configs
    configs.remove(template)
    # Keep the 4220 torque curve, CVT and brake settings on all four engines.
    torque_per_hp = float(template.find('motor').attrib['torqueScale']) / int(template.attrib['hp'])
    ratings = ((178, 0), (210, 5000), (235, 8500), (320, 31500))
    for number, (hp, price) in zip(engines.NUMBERS, ratings, strict=True):
        motor = deepcopy(template)
        motor.attrib.update(name=paint.NAME + number, hp=str(hp), price=str(price))
        motor.find('motor').set('torqueScale', f'{torque_per_hp * hp:.3f}')
        for badge in engines.NUMBERS:
            ET.SubElement(motor, 'objectChange', node='r3dTyp'+badge,
                          visibilityActive=str(badge == number).lower())
        configs.append(motor)
    motorized.find('motorStartDuration').text = str(sound.START_MS)
    motorized.find('exhaustEffects/exhaustEffect').set('node', 'exhaustPartical')


def _instruments(root):
    def needle(parent, name, value):
        lo, hi, start, end = instruments.GAUGES[name][-4:]
        ET.SubElement(parent, 'dashboard', displayType='ROT', rotAxis='3', groups='MOTOR_ACTIVE',
                      node='r3dNeedle'+name, valueType=value, minValueRot=str(lo), maxValueRot=str(hi),
                      minRot=str(-start), maxRot=str(-end))

    motor = root.find('motorized/dashboards')
    motor[:] = motor.findall("dashboard[@displayType='TEXT']")
    for text in motor:
        text.attrib.pop('textColor', None)
        text.attrib.update(font='GENERIC', textAlignment='CENTER', textSize='0.012')
        if text.get('valueType') == 'speed':
            text.attrib.update(groups='MOTOR_POST', textSize='0.011')
    for name, value in (('Temp', 'motorTemperature'), ('Speed', 'speed'), ('RPM', 'rpm')):
        needle(motor, name, value)
    for tank in root.findall('fillUnit//fillUnits/fillUnit'):
        tank[:] = []
        name = {'diesel': 'Fuel', 'def': 'Adblue', 'air': 'Air'}[tank.attrib['fillTypes']]
        needle(tank, name, 'fillLevel')
        if name == 'Fuel':
            ET.SubElement(tank, 'exactFillRootNode', node='exactFillRootNodeFuel')

    switch = ET.SubElement(root.find('crabSteering'), 'dashboards')
    for state, angle in enumerate(selector.ANGLES, 1):
        ET.SubElement(switch, 'dashboard', displayType='ROT', node=selector.REF, valueType='state',
                      states=str(state), rotAxis='1', minRot='0', maxRot=str(angle),
                      doInterpolation='true', interpolationSpeed='6')
    controls = root.find('drivable/dashboards')
    for name, value, start, end, rate in (
        ('r3dDriveLever', 'accelerationAxis', 0, 11, '3'),
        ('r3dHandThrottle', 'cruiseControlActive', -34, 0, '0.5'),
    ):
        ET.SubElement(controls, 'dashboard', displayType='ROT', groups='MOTOR_ACTIVE',
                      node=name, valueType=value, minRot=f'{start} 0 0', maxRot=f'{end} 0 0',
                      doInterpolation='true', interpolationSpeed=rate)


def _sensor(root):
    sensor = ET.SubElement(root, 'cropSensor')
    options = ET.SubElement(sensor, 'cropSensorConfigurations', isYesNoOption='true')
    for label, price in (('No', '0'), ('Yes', '14950')):
        option = ET.SubElement(options, 'cropSensorConfiguration',
                               name='$l10n_configuration_value'+label, price=price)
        if label == 'Yes':
            ET.SubElement(option, 'sensorLinkNode', node='cropSensorTop', type='SENSOR_TOP')
            for side, angle in (('Left', -30), ('Right', 30)):
                link = ET.SubElement(option, 'sensorLinkNode', node='cropSensor'+side,
                                     type='SENSOR_'+side.upper(), rotation='0 0 90')
                ET.SubElement(link, 'rotationNode', rotation=f'{angle} 0 0')


def create(ls22: Path, root: ET.Element):
    source = ET.parse(ls22 / 'fastrac4220.xml').getroot()
    for tag in ('base', 'wheels', 'crabSteering', 'speedRotatingParts', 'attacherJoints',
                'powerTakeOffs', 'connectionHoses', 'enterable', 'motorized', 'drivable',
                'licensePlates', 'animations', 'cylindered', 'suspensions', 'fillUnit',
                'ai', 'foliageBending', 'cropSensor', 'wearable', 'washable'):
        if tag == 'cropSensor':
            _sensor(root)
        else:
            root.append(source.find(tag))
    root.find('base/filename').text = 'r3dTrac.i3d'
    root.find('base/sounds').attrib.update(filename=sound.XML, volumeFactor='1.0')
    _wheels(root.find('wheels'))
    for part in root.findall('speedRotatingParts/speedRotatingPart'):
        part.set('node', part.get('node').replace('Back', 'Rear'))
    _hitches(root)
    _linkage(root.find('cylindered'))
    _seating(root.find('enterable'))
    _motors(root.find('motorized'))
    _instruments(root)
    for plate in root.findall('licensePlates/licensePlate'):
        front = plate.get('position') == 'FRONT'
        plate.set('placementArea', '0.18 0.26 0.10 0.26' if front else '0.2 0.26 0.2 0.26')
    for node, blade in (('wiperFront', wipers.FRONT), ('wiperBack', wipers.BACK)):
        animation = root.find(f"animations/animation[@name='{node}Animation']")
        animation[:] = animation.findall('sound')
        animation.insert(0, ET.Element('part', node=node, startTime='0.0', endTime=animation[0].get('endTime'),
                                       startRot=f'0 0 {-blade.angle}', endRot=f'0 0 {blade.angle}'))
    root.find("suspensions/suspension[@node='seat']").set('maxTranslation', '0.05 0.15 0.0')
    root.find('ai/collisionTrigger').attrib = {'useSize': 'true'}
    root.find('washable').set('fieldMultiplier', '3.5')
