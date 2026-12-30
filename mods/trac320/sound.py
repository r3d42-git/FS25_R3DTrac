"""Install the user-provided OM366 sounds in a fresh local vehicle build."""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import stacks

PREFAB_SHA = '1ea7470327016467af58983dd51c342e898ea822b66a49da1afd8fc2a93609f3'
XML = 'sounds/OM_366.xml'
START_MS = 5022  # Feldwerk GLS headers, engine, cabin and exhaust
AUTHOR = "Farming Dud's / Vassili_K98"
VERSION = '1.0.0.0'
LOAD = 'sounds/FD_MbTrac1600_Load_exh.gls'
COAST = 'sounds/FD_MbTrac1600_ret_exh.gls'


def prefab_files(path):
    if sha256(path.read_bytes()).hexdigest() != PREFAB_SHA:
        raise ValueError('Erwartet wird das geprüfte OM366-Prefab 1.0.0.0.')
    with ZipFile(path) as archive:
        clips = {name:archive.read(name) for name in archive.namelist()
                 if name.endswith('.gls') and name == 'sounds/'+Path(name).name}
        return archive.read(XML),clips


def prepare(folder, vehicle, prefab):
    raw, clips = prefab_files(prefab)
    (folder/'sounds').mkdir()
    schema='{http://www.w3.org/2001/XMLSchema-instance}noNamespaceSchemaLocation'
    root=ET.Element('sounds',{schema:'https://validation.gdn.giants-software.com/xml/fs25/vehicle_sounds.xsd'})
    base=ET.ElementTree(root)
    weather=ET.SubElement(ET.SubElement(root,'enterable'),'sounds')
    for kind in ('rain','hail'):
        effect=ET.SubElement(weather,kind,template=kind+'InVehicle',linkNodeOffset='0 3 0')
        if kind=='hail':
            effect.set('volumeScale','1.5')
        for curve,values in [('loopSynthesisRpm',[(0,0),(42,1)]),
                             ('volume',[(0,1),(25,1),(42,1.2)]),('pitch',[(0,1),(25,1),(42,1)])]:
            group=ET.SubElement(effect,curve)
            for speed,value in values:
                ET.SubElement(group,'modifier',type='SPEED',value=str(speed),modifiedValue=str(value))
    def bank(parent,key):
        return ET.SubElement(ET.SubElement(parent,key),'sounds')
    switches=bank(root,'lights')
    ET.SubElement(switches,'toggleLights',template='switch01')
    ET.SubElement(switches,'turnLight',template='switchTurnlight')
    hitch=bank(root,'attacherJoints')
    ET.SubElement(hitch,'attach',template='attach01')
    ET.SubElement(hitch,'hydraulic',template='hydraulicOpen02',volumeScale='3.5',pitchScale='0.6')
    ET.SubElement(bank(root,'drivable'),'waterSplash',template='waterSplash01')
    steering=bank(ET.SubElement(root,'ai'),'automaticSteering')
    for key in ('engage','disengage','lineEnd'):
        ET.SubElement(steering,key,template='gps'+key[0].upper()+key[1:]+'Fendt')
    ET.SubElement(ET.SubElement(root,'honk'),'sound',template='honkTruck')

    motor = ET.fromstring(raw).find('motorized')
    sounds = motor.find('sounds')
    # Both original gearbox entries refer to ret_exh. Route the positive
    # load curve to the supplied Load_exh sample, leaving overrun intact.
    drive, coast = sounds.findall(f"gearbox[@file='{COAST}']")
    assert drive.find("volume/modifier[@value='1.0']").get('modifiedValue') == '1.75'
    assert coast.find("volume/modifier[@value='-1.0']").get('modifiedValue') == '1.5'
    drive.set('file',LOAD)
    outlet = ' '.join(f'{v:.6f}' for v in stacks.OUTLET)
    offsets = {'FD_MbTrac_eng.gls':'0 1.60 1.75', 'FD_MbTrac_int.gls':'0 2.35 0',
               'FD_MbTrac_exh.gls':outlet, Path(LOAD).name:outlet, Path(COAST).name:outlet,
               'FD_Turbo.gls':'0.19 1.89 1.75', 'FD_MB_Getriebe.gls':'0 1.10 0.55'}
    for node in sounds:
        filename = Path(node.get('file','')).name
        if filename in offsets:
            node.set('linkNodeOffset',offsets[filename])
    root.insert(0,ET.Comment(' OM366 XML + GLS by [FD] Vassili_K98 / Farming Dud\'s '))
    root.insert(1,motor)
    ET.indent(base)
    base.write(folder/XML,encoding='utf-8',xml_declaration=True)
    for name,data in clips.items():
        (folder/name).write_bytes(data)
    vehicle.set('type','tractor')
    vehicle.find('base/sounds').attrib = dict(filename=XML,volumeFactor='1.0')
    vehicle.find('motorized/motorStartDuration').text = str(START_MS)
