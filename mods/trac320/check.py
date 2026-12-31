#!/usr/bin/env python3
"""Validate the standalone R3D-trac package and its OM366 sound prefab."""

import argparse
from collections import Counter
import copy
from decimal import Decimal
import hashlib
import json
import math
import os
import sound
import flashers
import identity
from identity import VEHICLE, SCENE
import equipment
import wipe
import drive
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


MOTORS = "motorized/motorConfigurations"
STEPS = 10
REFERENCE_EXTENSIONS = {
    ".anim", ".dds", ".gls", ".i3d", ".jpg", ".jpeg", ".ogg",
    ".png", ".shapes", ".wav", ".xml",
}
# Shop order, engine output and total price excluding all optional equipment.
ENGINES = (("180", 178, 118500), ("210", 210, 123500), ("235", 235, 127000), ("320", 320, 150000))
# Wheel ID, parent, dimensions after inheritance, price and number of duals.
WHEELS = (
    ("DEFAULT", None, "540_65R34", 0, 0),
    ("BROAD", "DEFAULT", "600_70R28 600_70R30", 2000, 0),
    ("BROAD_FLOAT", "DEFAULT", "710_60R30", 7000, 0),
    ("NARROW", "DEFAULT", "340_85R38", 1000, 0),
    ("TWIN_BACK_NARROW", "NARROW", "340_85R38", 3000, 2),
    ("TWIN_ALL_NARROW", "NARROW", "340_85R38", 6000, 4),
    ("TWIN_BACK", "DEFAULT", "540_65R34", 5000, 2),
    ("TWIN_ALL", "DEFAULT", "540_65R34", 8000, 4),
    ("COMMUNAL", "DEFAULT", "440_80R34", 1000, 0),
)
AXLES = (("axisFrontLeft", "wheelFrontLeft"), ("axisFrontRight", "wheelFrontRight"),
         ("wheelBackLeftAxis", "wheelBackLeft"), ("wheelBackRightAxis", "wheelBackRight"))


def run_command(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)


def feldwerk(app, *args):
    result = run_command(app, *args)
    if result.returncode:
        raise ValueError(f"Feldwerk {args[0]} fehlgeschlagen: {result.stderr.strip()}")
    return json.loads(result.stdout)


def tree(element):
    if element is None:
        return None
    return (element.tag, element.attrib, (element.text or "").strip(),
            tuple(tree(child) for child in element))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_archive(archive, require):
    names = archive.namelist()
    require(len(names) == len(set(names)), "Doppelte ZIP-Einträge")
    require(len(names) == len({name.casefold() for name in names}),
            "ZIP-Einträge kollidieren ohne Beachtung der Großschreibung")
    for item in archive.infolist():
        path = PurePosixPath(item.filename)
        require(not path.is_absolute() and ".." not in path.parts
                and "\\" not in item.filename and ":" not in item.filename,
                f"Unsicherer ZIP-Dateipfad {item.filename}")
        require((item.external_attr >> 16) & 0o170000 != 0o120000,
                f"Symbolischer Link im ZIP: {item.filename}")
    require(archive.testzip() is None, "ZIP-Prüfsumme eines Eintrags ist fehlerhaft")
    return {entry.filename for entry in archive.infolist() if not entry.is_dir()}


def schema_names(member):
    if member.endswith(".i3d"):
        return "i3d-1.6"
    if member == "modDesc.xml":
        return "modDesc"
    if member == flashers.LIGHT:
        return "beaconLight"
    if member == VEHICLE:
        return "vehicle"
    if member.startswith("sounds/") and member.endswith(".xml"):
        return "vehicle_sounds"
    return None


def schema_messages(archive, member, schema, temp_dir):
    xsd = temp_dir / "input.xml"
    xsd.write_bytes(archive.read(member))
    result = run_command("xmllint", "--nonet", "--noout", "--schema", schema, xsd)
    if result.returncode == 0:
        return Counter()
    if result.returncode != 3:
        raise ValueError(f"XSD-Prüfung für {member} fehlgeschlagen: {result.stderr.strip()}")
    messages = []
    for line in result.stderr.splitlines():
        if line.endswith(" fails to validate"):
            continue
        messages.append(re.sub(rf"^{re.escape(str(xsd))}:\d+:\s*", "", line))
    return Counter(messages)


def inspect_xml(archive, names, data, temp_dir):
    missing = Counter()
    warnings = {}
    number_of_references = 0
    schema_dir = data.parent / "shared/xml/schema"
    for member in sorted(names):
        if PurePosixPath(member).suffix.lower() not in {".xml", ".i3d"}:
            continue
        root = ET.fromstring(archive.read(member))
        schema = schema_names(member)
        if schema:
            warnings[member] = schema_messages(
                archive, member, schema_dir / f"{schema}.xsd", temp_dir)
        for node in root.iter():
            for value in [*node.attrib.values(), (node.text or "").strip()]:
                suffix = PurePosixPath(value).suffix.lower()
                if suffix not in REFERENCE_EXTENSIONS or "\n" in value:
                    continue
                number_of_references += 1
                alternatives = {
                    ".png": ".dds", ".wav": ".ogg",
                }
                targets = [value]
                if suffix in alternatives:
                    targets.append(value[:-len(suffix)] + alternatives[suffix])
                if value.startswith("$data/"):
                    found = any((data / target[6:]).is_file() for target in targets)
                else:
                    found = any(
                        str(PurePosixPath(member).parent / target) in names or target in names
                        for target in targets
                    )
                if not found:
                    missing[f"{member} <{node.tag}> {value}"] += 1
    return warnings, missing, number_of_references


def check_sound(app, prefab, package, vehicle, work, require):
    raw, clips = sound.prefab_files(prefab)
    require(vehicle.find("base/sounds").attrib == {"filename":sound.XML,"volumeFactor":"1.0"}
            and len(vehicle.findall("base/sounds")) == 1, "OM366 nicht als einzige Sound-XML aktiv")
    require(vehicle.findtext("motorized/motorStartDuration") == str(sound.START_MS), "Startzeit")
    require({n for n in package.namelist() if n.startswith("sounds/")} == set(clips) | {sound.XML},
            "Fehlende oder überzählige Sounddateien")
    doc = ET.fromstring(package.read(sound.XML))
    motor = doc.find("motorized/sounds")
    expected = ET.fromstring(raw).find("motorized/sounds")
    expected.find(f"gearbox[@file='{sound.COAST}']").set("file",sound.LOAD)
    for block in (expected,motor):
        for node in block:
            node.attrib.pop("linkNodeOffset",None)
    require(tree(expected)==tree(motor), "Abweichende OM366-Kennlinien oder Kanäle")
    refs = {e.get("file") for e in motor if e.get("file","").endswith(".gls")}
    require(refs == set(clips) and len(clips)==10, "Unvollständige GLS-Belegung")
    # Feldwerk reads audio sources from I3D. A temporary scene tests the exact
    # bytes in the packed vehicle and is never part of the mod.
    probe = ET.Element("i3D",name="OM366",version="1.6")
    files,scene = ET.SubElement(probe,"Files"),ET.SubElement(probe,"Scene")
    (work/"sounds").mkdir(exist_ok=True)
    for i,name in enumerate(sorted(clips),1):
        content = package.read(name)
        require(content==clips[name], "Geänderte Aufnahme: "+name)
        (work/name).write_bytes(content)
        ET.SubElement(files,"File",fileId=str(i),filename=name)
        ET.SubElement(scene,"AudioSource",fileId=str(i),nodeId=str(i),name=Path(name).stem,
                      range="60",innerRange="2")
    ET.ElementTree(probe).write(work/"OM366.i3d")
    result = feldwerk(app,"audio",work/"OM366.i3d","--check")
    require(not result["errors"] and not result["missing_ids"] and result["file_count"]==10
            and all(f.get("frames",0)>0 and f.get("loop_synthesis") for f in result["files"]),
            "Feldwerk kann die GLS-Dateien nicht vollständig lesen")
    for f in result["files"]:
        if f["path"] in ("sounds/FD_MbTrac_eng.gls","sounds/FD_MbTrac_int.gls","sounds/FD_MbTrac_exh.gls"):
            require(round(f["loop_synthesis"]["start_ms"])==sound.START_MS,"GLS-Startzeit abweichend")
    return {"prefab_sha256":sound.PREFAB_SHA,"dateien":result["files"],"fehler":result["errors"]}


def torque_scale(hp):
    return str((Decimal("0.993") * hp / 235).quantize(Decimal("0.001")))


def check_motors(vehicle, require):
    motors = vehicle.findall(f"{MOTORS}/motorConfiguration")
    for option, (number, hp, total) in zip(motors, ENGINES, strict=True):
        name = "R3D-trac" + number
        require(option.get("hp") == str(hp) and option.get("name") == name
                and option.get("price") == str(total - ENGINES[0][2]), "Motoroption " + name)
        badges = [(n.get("node"), n.get("visibilityActive")) for n in option.findall("objectChange")]
        require(badges == [("r3dTyp"+code, str(code == number).lower()) for code, _, _ in ENGINES],
                "Haubenschilder " + name)
        motor = option.find("motor")
        require(motor.attrib == dict(torqueScale=torque_scale(hp), minRpm="850", maxRpm="2200",
                                     maxForwardSpeed="65", maxBackwardSpeed="22", brakeForce="7.5",
                                     lowBrakeForceScale="0.22"), "Motordaten " + name)
        require([(float(t.get("normRpm")), float(t.get("torque"))) for t in motor.findall("torque")]
                == [(.45,.9), (.5,.97), (.59,1), (.72,1), (.86,.88), (1,.72)], "Drehmomentkurve " + name)
        require(option.find("transmission").attrib == dict(
            name="$l10n_info_transmission_cvt", minForwardGearRatio="10.2", maxForwardGearRatio="300",
            minBackwardGearRatio="32", maxBackwardGearRatio="300"), "CVT " + name)
    diffs = vehicle.findall("motorized/differentialConfigurations//differential")
    require([d.attrib for d in diffs] == [
        dict(wheelIndex1="1", wheelIndex2="2", torqueRatio="0.5", maxSpeedRatio="1.8"),
        dict(wheelIndex1="3", wheelIndex2="4", torqueRatio="0.5", maxSpeedRatio="1.9"),
        dict(differentialIndex1="1", differentialIndex2="2", torqueRatio="0.5", maxSpeedRatio="1.2"),
    ], "Differentiale und Achszuordnung")


def check_wheels(vehicle, require):
    wheels = vehicle.find("wheels")
    require(wheels.find(".//fender") is None, "Die festen Kotflügel dürfen nicht mitlenken")
    require(wheels.find("rimMaterial").get("materialTemplateName") == "MERCEDES_TRAC_SILBERDISTEL_BRIGHT",
            "Felgengrundfarbe")
    require([e.get("rotMax") for e in wheels.findall("ackermannSteeringConfigurations/ackermannSteering")]
            == ["34","31","19"], "Lenkwinkel der Reifensätze")
    configs = wheels.findall("wheelConfigurations/wheelConfiguration")
    require(len(configs) == len(WHEELS), "Anzahl Radkonfigurationen")
    for config, (key, parent, size, price, duals) in zip(configs, WHEELS, strict=True):
        group = config.find("wheels")
        require(config.get("saveId") == key and config.get("price") == str(price)
                and group.get("baseConfig") == parent and len(group.findall("wheel")) == 4,
                "Radkonfiguration " + key)
        if parent:
            require(group.find(".//physics") is None, "Abweichende Radphysik bei " + key)
        if not duals:
            require(all(w.get("dimensions") == size for w in group), "Reifengröße " + key)
        if key == "NARROW":
            require(group.get("isCareWheelConfiguration") == "true", "Pflegereifen")
    physics = configs[0].findall("wheels/wheel/physics")
    for i, (part, (axis, drive_node)) in enumerate(zip(physics, AXLES, strict=True)):
        rates = ("54", "38", "0.15", "0.02", "2.3") if i < 2 else ("42", "40", "0.25", "0.04", "2.2")
        require(part.get("repr") == axis and part.get("driveNode") == drive_node
                and tuple(part.get(k) for k in ("spring","damper","suspTravel","yOffset","restLoad")) == rates
                and part.get("initialCompression") == "25" and part.get("forcePointRatio") == "0.3"
                and part.get("damperCompressionHighSpeed") == "5.4"
                and part.get("damperRelaxationHighSpeed") == "21", "Radaufhängung " + axis)
    modes = vehicle.findall("crabSteering/steeringMode")
    dial = vehicle.findall("crabSteering/dashboards/dashboard")
    for i, (mode, indicator, angle, offset) in enumerate(zip(
            modes, dial, ("22.5","-22.5","67.5","-67.5"), ("0","0","15","-15"), strict=True), 1):
        require([(w.get("index"), w.get("offset"), w.get("locked") == "true") for w in mode] ==
                [(str(j),offset,i == 2 and j > 2) for j in range(1,5)], f"Lenkmodus {i}")
        require(indicator.attrib == dict(displayType="ROT", valueType="state", states=str(i),
                    node="r3dSteeringDial", rotAxis="1", minRot="0", maxRot=angle,
                    doInterpolation="true", interpolationSpeed="6"), f"Lenkwahlschalter {i}")
    controls = vehicle.findall("drivable/dashboards/dashboard")
    require([(e.get("node"),e.get("valueType"),e.get("minRot"),e.get("maxRot")) for e in controls] == [
        ("brakePedal","decelerationAxis","0 0 0","-15 0 0"), ("gasPedal","accelerationAxis","0 0 0","15 0 0"),
        ("r3dDriveLever","accelerationAxis","0 0 0","11 0 0"),
        ("r3dHandThrottle","cruiseControlActive","-34 0 0","0 0 0")], "Pedale, Fahrhebel oder Handgas")


def check_hitches(vehicle, require):
    joints = vehicle.find("attacherJoints")
    rear, = joints.findall("attacherJoint")
    choices = joints.find("attacherJointConfigurations")
    front, high, low, tow = choices[0].findall("attacherJoint")
    require([j.get("node") for j in (rear, front, high, low, tow)] == [
        "attacherJointBack", "attacherJointFront", "trailerAttacherJointBack",
        "trailerAttacherJointBackLow", "trailerAttacherJointFront"]
        and front.get("useTopLights") == "false" and tow.get("jointType") == "trailer"
        and low.get("jointType") == "trailerLow" and high.get("jointType") == "trailer",
        "Reihenfolge oder Typ der Anschlüsse")
    for kg, option in zip((500,1000,1500), choices[1:], strict=True):
        hook, upper, lower = option.findall("attacherJoint")
        expected = copy.deepcopy(tow)
        expected.attrib.update(node=f"r3dTow{kg}", useTopLights="false")
        for change in expected.findall("objectChange"):
            expected.remove(change)
        require(tree(hook)==tree(expected) and tree(upper)==tree(high) and tree(lower)==tree(low),
                f"Zugmaul oder Heckkupplung {kg} kg")
    front_nodes = "attacherJointFront trailerAttacherJointFront"
    require([p.attrib for p in vehicle.findall("powerTakeOffs/output")] == [
        dict(outputNode="ptoBack", attacherJointIndices="1 3 4"),
        dict(outputNode="ptoFront", attacherJointNodes=front_nodes)], "Zapfwellenzuordnung")
    ports = vehicle.findall("connectionHoses/target")
    expected = {f"hydraulic{direction}{i:02}" for direction in ("In","Out") for i in range(1,8)}
    expected.update(("electricFront","electricBack","airDoubleOrange","airDoubleYellow"))
    require(len(ports) == len(expected) and {p.get("node") for p in ports} == expected,
            "Unvollständige Schlauchanschlüsse")
    for port in ports:
        name = port.get("node")
        if name.endswith(("06", "07", "Front")):
            require(port.get("attacherJointNodes") == front_nodes + " r3dTow500 r3dTow1000 r3dTow1500"
                    and "attacherJointIndices" not in port.attrib, "Frontanschluss " + name)
        else:
            require(port.get("attacherJointIndices") == "1 3 4" and "attacherJointNodes" not in port.attrib,
                    "Heckanschluss " + name)
        if name.startswith("hydraulic"):
            active, inactive = ("0 0 0", "-90 0 0") if name.endswith("06") else ("80 0 0", "0 0 0")
            require(port.get("type") == name[:-2] and port.find("objectChange").attrib == dict(
                node=name+"_cover", rotationActive=active, rotationInactive=inactive), "Hydraulikdeckel " + name)
    hoses = vehicle.findall("connectionHoses/toolConnectorHose")
    for hose, node in zip(hoses, ("rightPipe","bottomPipe01","bottomPipe02","bottomPipe03","bottomPipe04"), strict=True):
        require(hose.get("mountingNode") == node and hose.find("startTarget").get("node")==node+"_frontConnector"
                and hose.find("endTarget").get("node")==node+"_backConnector", "Werkzeugschlauch " + node)
    hydraulic = vehicle.find("cylindered")
    require([e.tag for e in hydraulic] == ["movingTools","movingParts"] and
            [e.get("node") for e in hydraulic.find("movingTools")] ==
            ["attacherJointFrontArmBottom","attacherJointBackArmBottom"], "Hydraulikwerkzeuge")
    parts = hydraulic.find("movingParts")
    names = {p.get("node") for p in parts}
    require(len(names)==len(parts)==23 and all(e.get("node") in names for e in hydraulic.iter("dependentPart")),
            "Fehlende oder mehrfache Hydraulikbauteile")
    for part in parts:
        name = part.get("node")
        base = name.replace("stabiliser","stabilizer")
        point = ("mainArmHydraulic" if base=="mainArmHyd" else base) + "Ref"
        require(part.get("referencePoint")==point and part.get("referenceFrame") in (point,point+"Frame"),
                "Hydraulikbezug " + name)


def check_vehicle_xml(vehicle, require):
    require(vehicle.get("type")==wipe.TYPE and vehicle.findtext("base/filename")==SCENE,
            "Fahrzeugtyp oder Szenenpfad")
    require(vehicle.find("base/size").attrib == dict(width="3.8", height="3.35", length="6"),
            "Fahrzeugabmessungen")
    require(vehicle.find("wearable").attrib == dict(wearDuration="480",workMultiplier="5",fieldMultiplier="2")
            and vehicle.find("washable").attrib == dict(dirtDuration="90",washDuration="1",
                                                       workMultiplier="3",fieldMultiplier="3.5"),
            "Verschleiß oder Verschmutzung")
    seat, torso = vehicle.findall("suspensions/suspension")
    require(seat.get("node")=="seat" and seat.get("minTranslation")=="-0.05 -0.15 0.0"
            and seat.get("maxTranslation")=="0.05 0.15 0.0" and torso.get("useCharacterTorso")=="true",
            "Federweg des Fahrersitzes")
    tanks = vehicle.findall("fillUnit//fillUnits/fillUnit")
    consumers = vehicle.findall("motorized/consumerConfigurations//consumer")
    for i, (tank, consumer, spec) in enumerate(zip(tanks, consumers,
            (("diesel","390","70"),("def","45","3.5"),("air","3000","225")), strict=True), 1):
        fuel, capacity, usage = spec
        require(tank.get("fillTypes")==fuel and tank.get("capacity")==capacity and consumer.get("fillType")==fuel
                and consumer.get("fillUnitIndex")==str(i) and consumer.get("usage")==usage, "Verbraucher " + fuel)
    animations = vehicle.findall("animations/animation")
    wipers = vehicle.findall("wipers/wiper")
    for animation, wiper, spec in zip(animations, wipers, (
            ("wiperFront",78,"1.2",[(.75,2),(.75,0),(1.1,0)]),
            ("wiperBack",76,"1",[(1,2)])), strict=True):
        node, angle, duration, speeds = spec
        part, = animation.findall("part")
        require(animation.get("name")==wiper.get("animName")==node+"Animation" and
                [(float(e.get("animSpeed")),float(e.get("animPause"))) for e in wiper]==speeds and
                part.get("node")==node and part.get("startRot")==f"0 0 -{angle}" and
                part.get("endRot")==f"0 0 {angle}" and float(part.get("startTime"))==0 and
                part.get("endTime")==duration, "Wischerachse oder Wischzeit " + node)
        require([(s.get("template"), s.get("direction"), s.get("linkNode"), s.get("endTime"))
                 for s in animation.findall("sound")] == [("wiper1","1",node,duration),("wiper2","-1",node,duration)],
                "Wischersound " + node)
    check_hitches(vehicle, require)
    check_motors(vehicle, require)
    check_wheels(vehicle, require)


def check_equipment(vehicle, desc, scene, require):
    require(vehicle.findtext("storeData/price") == "118500", "Basispreis des R3D-trac")
    require(vehicle.findtext("storeData/name") == "R3D-trac" and
            all(desc.findtext("title/"+lang) == "R3D-trac" for lang in ("de", "en")),
            "Schreibweise des Fahrzeugnamens")
    removed = ("frontloader","design3","design5","design6","design7","design8","design9","designColor4")
    require(all(vehicle.find(t+"Configurations") is None for t in removed), "Überflüssige Shop-Option")
    texts = desc.findall("l10n/text")
    labels = {item.attrib["name"]: item for item in texts}
    require(len(labels)==len(texts), "Doppelte Lokalisierungsschlüssel")
    local = {"configuration_"+key for key in ("beacons","nobeacon","Beacon1","Beacon2","Beacon3",
                                               "strobes","side","grill","both","valueWheelFloatation")}
    require({k for k in labels if k.startswith("configuration_")} == local,
            "Fehlende oder überflüssige Zubehörtexte")
    for key in local:
        require(key in labels and all((labels[key].findtext(lang) or "").strip() for lang in ("de","en")),
                "Unvollständige Übersetzung " + key)
    for document in (vehicle,desc,scene):
        raw = ET.tostring(document,encoding="unicode")
        for marker in ("interactiveControl","actionIC_",'"ic_', "windowControl","icWindows",
                       "configurationSets","Bernstein","frontloader","quicke","hauer",
                       "subJoystick","Ladehebel","strutL","strutR","rearWindowAnim",
                       "doorLeftAnim","doorRightAnim","AXIS_CRANE_TOOL"):
            require(marker.lower() not in raw.lower(), "Ausgebautes Zubehör gefunden: " + marker)
    for name, modes in (("r3dTop", "0 3"), ("r3dAux", "3")):
        lamp = vehicle.find(f"lights/defaultLights/defaultLight[@node='{name}']")
        require(lamp is not None and lamp.get("lightTypes") == modes and
                all(lamp.get(flag) != "true" for flag in ("isTopLight", "isBottomLight")),
                "Sonderumschaltung an der Scheinwerferkonsole " + name)
    require(not any("airhorn.i3d" in e.get("filename","").lower() for e in vehicle.iter()),
            "Dachhörner werden noch geladen")
    nodes = {e.get("nodeId"):e for e in scene.find("Scene").iter()}
    require(all(item.get("nodeId") in nodes for item in scene.findall("UserAttributes/UserAttribute")),
            "Benutzerattribut ohne Szenenknoten")
    require("jcb" not in (ET.tostring(vehicle) + ET.tostring(desc)).decode().lower(),
            "Herstellername in Fahrzeug- oder Shop-XML")
    pivots = (277,279,486,487,432,435,500,510)
    require(all(nodes[str(i)].tag == "TransformGroup" and len(nodes[str(i)]) for i in pivots),
            "Träger für aktive Bauteile fehlt")
    require({n.get("nodeId") for n in nodes.values() if n.get("nonRenderable")=="true"} ==
            {"1","24","543","554","555","557"}, "Physikkörper, Tankauslöser oder Schattenbereich")
    material_ids = {i for n in nodes.values() for i in n.get("materialIds","").split(",") if i}
    require(material_ids == {m.get("materialId") for m in scene.find("Materials")},
            "Ungenutzte oder fehlende Materialien")
    files = scene.find("Files")
    refs = {n.get(k) for section in scene if section is not files for n in section.iter()
            for k in ("fileId","customShaderId") if k in n.attrib}
    require(refs == {f.get("fileId") for f in files}, "Ungenutzte oder fehlende Textur- und Shaderpfade")
    require(nodes["148"] in nodes["147"] and nodes["148"].get("name") == "player_leftHand"
            and nodes["147"].find("./TransformGroup[@name='FW_Handrad']/Shape[@name='Handrad_silver']") is not None,
            "Anbindung von Hand, Lenkrad und Triquetta")
    require(nodes["285"].find("./TransformGroup[@name='FW_Fahrersitz']/Shape[@name='Fahrersitz_seatInset']") is not None
            and all(nodes[i] in nodes["285"] for i in ("287","289"))
            and all(nodes["285"].find(f"TransformGroup[@name='FW_{name}']") is not None
                    for name in ("Fahrhebel","Handgas"))
            and nodes["550"].get("skinBindNodeIds") == "556 289", "Sitzfederung oder Konsole")
    require(all(nodes[i].tag == "Shape" and nodes[i].get("nonRenderable") != "true"
                for i in ("324","325","327")), "Pedale fehlen")
    stalk = nodes["421"].find("TransformGroup[@name='FW_Blinkstock']")
    require(stalk is not None and {n.get("name") for n in stalk.findall("Shape")
            if n.get("nonRenderable") != "true"} == {"Blinkstock_black","Blinkstock_rubber","Blinkstock_dialPrint"},
            "Blinkerhebel unvollständig")
    for key, value, low, high, angle in (("Speed","speed",0,70,126), ("RPM","rpm",0,3000,126),
                                         ("Temp","motorTemperature",40,120,53),
                                         ("Air","fillLevel",0,3000,110), ("Fuel","fillLevel",0,390,65),
                                         ("Adblue","fillLevel",0,45,53)):
        ref = "r3dNeedle"+key
        matches = vehicle.findall(f".//dashboard[@node='{ref}']")
        require(len(matches)==1 and matches[0].attrib == dict(
            node=ref, valueType=value, groups="MOTOR_ACTIVE", displayType="ROT", rotAxis="3",
            minValueRot=str(low), maxValueRot=str(high), minRot=str(angle), maxRot=str(-angle)),
            "Messbereich " + ref)
        path = vehicle.find(f"i3dMappings/i3dMapping[@id='{ref}']").get("node")
        needle = scene.find("Scene")[0]
        for index in path.removeprefix("0>").split("|"):
            needle = needle[int(index)]
        require(needle.tag=="Shape" and needle.get("name").startswith("Zeiger"+key+"_")
                and needle.get("rotation")==f"0 0 {angle}", "Zeigerachse " + ref)
    require(nodes["101"].get("translation") == "0.997 2.108 0.930" and
            nodes["102"].get("translation") == "-1.994 0 0" and nodes["102"] in nodes["101"],
            "Lichtkegel der Doppelscheinwerfer")
    for part in ("Dachluke", "GPS", "Antenne", "Heckschrift", "Aussenspiegel", "Leuchten"):
        require(len(scene.findall(f".//TransformGroup[@name='FW_{part}']")) == 1, part)
    glass = scene.find("Materials/Material[@name='fw_opticGlass']")
    require(glass.get("alphaBlending") == "true" and 0 < float(glass.get("diffuseColor").split()[3]) < .5,
            "Streuscheiben nicht transparent")
    mirrors = {e.get("node") for e in vehicle.findall(".//mirrors/mirror")}
    require(mirrors == {"decalMirrorLeftBig","decalMirrorRightBig","decalMirrorInterior"},
            "Aktive Spiegel")
    cams = {e.get("node"):e.get("useMirror") for e in vehicle.findall("enterable//camera")}
    for name in ("indoorCamera","outdoorCamera","passengerSeatCamera1"):
        require(cams.get(name) == "true", "Spiegel deaktiviert für " + name)
    native = scene.find("Materials/Material[@materialId='57']")
    require(native.get("customShaderId")=="10" and
            native.find("Reflectionmap").get("type")=="planar" and
            scene.find("Files/File[@fileId='10']").get("filename")=="$data/shaders/mirrorShader.xml",
            "Originaler Spiegel-Shader fehlt")
    backing = scene.find("Materials/Material[@name='fw_backing']")
    cover = scene.find(".//Shape[@name='Aussenspiegel_backing']")
    require(cover.get("materialIds")==backing.get("materialId") and
            backing.get("alphaBlending")!="true" and float(backing.get("diffuseColor").split()[3])==1
            and cover.get("visibility")!="false" and cover.get("nonRenderable")!="true",
            "Spiegelgehäuse hinten offen")
    for color in ("ruby","amber"):
        lens = scene.find(f"Materials/Material[@name='fw_{color}Glass']")
        require(lens.get("alphaBlending")=="true" and 0<float(lens.get("diffuseColor").split()[3])<1,
                "Farbige Streuscheibe " + color)
    for i in ("434","436","438"):
        require(nodes[i].get("materialIds")=="57" and nodes[i].get("nonRenderable")!="true",
                "Spiegelfläche " + i)
    for key,(tag,types,emit) in equipment.CHANNELS.items():
        ref = "r3d" + key[3:]
        path = vehicle.find(f"i3dMappings/i3dMapping[@id='{ref}']").get("node")
        surface = scene.find("Scene")[0]
        for index in path.removeprefix("0>").split("|"):
            surface = surface[int(index)]
        require(surface.get("name")=="Leuchten_"+key, ref)
        mat = scene.find("Materials/Material[@materialId='"+surface.get("materialIds")+"']")
        switches = vehicle.findall(f"lights/*/{tag}[@node='{ref}']")
        if tag.startswith("turnLight"):
            require(surface.get("visibility")!="false" and not mat.get("emissiveColor")
                    and mat.get("customShaderVariation")=="staticLight_vertex"
                    and mat.get("customShaderId")=="14"
                    and scene.find("Files/File[@fileId='14']").get("filename")=="$data/shaders/vehicleShader.xml",
                    "Blinkershader " + ref)
            params = {e.get("name"):e.get("value") for e in mat.findall("CustomParameter")}
            require(params.get("blinkSimple")=="1 0" and params.get("lightTypeBitMask")=="1"
                    and params.get("lightIds0")=="0 0 0 0", "Blinktakt " + ref)
            require(len(switches)==1 and switches[0].get("uvSlotIndex")=="1"
                    and switches[0].get("intensity")=="6" and switches[0].get("toggleVisibility")!="true",
                    "Blinkerschaltung " + ref)
        else:
            require(surface.get("visibility")=="false" and mat.get("emissiveColor")==emit, "Lichtfarbe " + ref)
            require(len(switches)==1 and switches[0].get("lightTypes")==types and
                    switches[0].get("toggleVisibility")=="true", "Schaltung " + ref)
    sources=set()
    for profile in ("low","high"):
        for direction,sign in (("Left",1),("Right",-1)):
            links=vehicle.findall(f"lights/realLights/{profile}/turnLight{direction}")
            require(len(links)==2, "Blinklichtquellen " + profile + direction)
            ends=set()
            for link in links:
                ref=link.get("node")
                path=vehicle.find(f"i3dMappings/i3dMapping[@id='{ref}']").get("node")
                spot=scene.find("Scene")[0]
                for index in path.removeprefix("0>").split("|"):
                    spot=spot[int(index)]
                x,y,z=map(float,spot.get("translation").split())
                require(spot.tag=="Light" and spot.get("name")==ref and sign*x>1
                        and spot.get("type")=="spot" and spot.get("color")=="1 0.29 0.012"
                        and float(spot.get("range"))>=5 and spot.get("emitDiffuse")=="true",
                        "Blinkerschein " + ref)
                ends.add(z>0)
                sources.add(spot.get("nodeId"))
            require(ends=={True,False}, "Blinklicht vorn und hinten " + direction)
    require(len(sources)==8, "Getrennte Lichtquellen pro Qualitätsstufe")


def check_mappings(vehicle, scene, require):
    # Resolve index paths independently of Feldwerk and check all technical
    # references, including the space-separated lists used for front ballast.
    names = {}
    locations = {}
    def visit(node, path):
        locations[path] = node
        for i, child in enumerate(node):
            visit(child, path + ("" if path.endswith(">") else "|") + str(i))
    for i, root in enumerate(scene.find("Scene")):
        visit(root, str(i)+">")
    require(len({e.get("nodeId") for e in locations.values()})==len(locations), "Doppelte I3D-Knoten-ID")
    for mapping in vehicle.find("i3dMappings"):
        name = mapping.attrib["id"]
        target = locations.get(mapping.attrib["node"])
        require(name not in names and target is not None, "Knotenzuordnung " + name)
        if target is None:
            continue
        if not name.startswith(("fw","r3d")):
            require(target.get("name") == name, "Falscher Zielknoten " + name)
        names[name] = int(target.attrib["nodeId"])
    fields = {"node","nodes","referenceNode","referencePoint","referenceFrame","localReferencePoint",
              "linkNode","realLight","translationNode","rotateNode","mountingNode","baseNode","outputNode",
              "rotationNode","additionalMassNode","leftNode","rightNode","targetNode","driveNode",
              "repr","hide","exitPoint","shadowFocusBox","attacherJointNodes"}
    referenced = {ref for e in vehicle.iter() if e.tag != "i3dMapping"
                  for key, value in e.attrib.items() if key in fields for ref in value.split()}
    missing = referenced - names.keys()
    require(not missing, f"Fehlende Knotenzuordnungen: {sorted(missing)}")
    retired = {"workLights","turnLights","backLights","worklightOval","ic_outdoorTrigger","fenderLeft","fenderRight",
               "screenLight","screenLight1","fwDeck","moduleFrame","moduleJoint","markerRight","markerLeft"}
    obsolete = sorted(retired.intersection(names))
    require(not obsolete, f"Ausgediente Knotenzuordnungen: {obsolete}")
    return names


def check_resolved_wheels(configs, mappings, require):
    for config, (key, parent, size, price, duals) in zip(configs, WHEELS, strict=True):
        require(config["save_id"] == key and config["base_config"] == parent and config["price"] == price
                and not config["warnings"] and len(config["wheels"]) == 4, "Feldwerk-Radsatz " + key)
        rgb = config["rim_color"]
        require(len(rgb)==3 and all(math.isclose(c, linear**(1/2.2), abs_tol=1e-6)
                for c, linear in zip(rgb, (.7485,.7286,.4905))), "Felgengrundfarbe " + key)
        for i, (wheel, (axis, drive_node)) in enumerate(zip(config["wheels"], AXLES, strict=True)):
            dual = i >= 4-duals
            offset = .25 if parent=="NARROW" else .05
            require(wheel["repr"]==mappings[axis] and wheel["drive_node"]==mappings[drive_node]
                    and wheel["left"]==(i%2==0) and wheel["dimensions"]==size and wheel["dimensions_driven"]
                    and wheel["width"]>0 and wheel["radius"]>wheel["rim_radius"]>0
                    and len(wheel["additional"])==len(wheel["additional_offsets"])==int(dual)
                    and all(math.isclose(value, offset, abs_tol=1e-6) for value in wheel["additional_offsets"]),
                    f"Feldwerk-Rad {key} {axis}")


def check_physics(data, wheel, case, require):
    schema, physics = data["schema"], data["physics"]
    require(not schema["mapping_issues"] and not schema["warnings"] and not data["appearance"]["warnings"]
            and not physics["unresolved_references"], f"{case}: fehlende Zuordnung oder Konfigurationswarnung")
    require([(c["node"], c["mass"], c["solver_iteration_count"]) for c in schema["components"]]
            == [(1,3970,15),(557,3800,30)] and not schema["collision_pairs"], f"{case}: Fahrzeugaufbau")
    axle, = schema["joints"]
    require((axle["node"], axle["component1"], axle["component2"]) == (14,1,2)
            and axle["rot_limit"] == [0,0,10] and axle["rot_limit_spring"] == [0,0,4000]
            and axle["rot_limit_damping"] == [0,0,75] and not axle["enable_collision"],
            f"{case}: Vorderachsgelenk")
    forms = {body["id"]: Counter((f["id"], f["group"], f["mask"], f["sensor"]) for f in body["forms"])
             for body in physics["bodies"]}
    body = (0x10004, 0xfe3ffb83, False)
    expected = {1: Counter([(1,*body),(543,0x40000000,0x20000000,False),(554,*body),(555,*body)]),
                557: Counter([(557,*body)])}
    # Each twin uses the same drive node twice, once per wheel collider.
    duals = WHEELS[wheel-1][-1]
    for i, (_, drive_node) in enumerate(AXLES):
        target = schema["mappings"][drive_node]
        expected[557 if i < 2 else 1][(target, 0xffffffff, 0xffffffff, False)] = 1 + (i >= 4-duals)
    require(forms == expected and physics["sensors"] == 0 and physics["dynamic"] == 2,
            f"{case}: Kollisionskörper oder Tankeinfüllstutzen")
    require(physics["steps"] == STEPS and physics["wheel_colliders"] == 4 + duals,
            f"{case}: Physikschritte oder Radkollider")
    notices = {"Kinematische Hilfskörper am Fahrzeug: 1. Sie folgen ihrer Komponente ohne eigene Animation.",
               "Dynamische Formen und Trigger verwenden konvexe Hüllen je Mesh. Aussparungen können sich schließen."}
    warnings = set(physics["warnings"]) - notices
    require(not warnings, f"{case}: unerwartete Physikwarnungen {sorted(warnings)}")


def check_feldwerk(app, candidate, mappings, require, report):
    mod = feldwerk(app, "mod-check", candidate)
    require(mod["title"] == "R3D-trac", "Falscher Titel in Feldwerk")
    require(mod["items"] == [VEHICLE] and mod["scenes"] == [SCENE],
            "Feldwerk: Fahrzeug- oder Szenenpfad fehlt")
    require(feldwerk(app, "vehicles", candidate)["entries"] == [VEHICLE],
            "Feldwerk: Fahrzeugliste abweichend")
    report["mod_check"] = {"dateien": len(mod["files"]), "warnungen": mod["warnings"]}
    # Feldwerk only inventories scripts. Preserve its notice and test our
    # byte-matched sources independently, never execute a supplied ZIP.
    result = run_command('luajit', Path(__file__).with_name('check_wipe.lua'),
                         Path(__file__).with_name(wipe.SCRIPT))
    require(result.returncode == 0 and result.stdout.strip() == "Wischertest OK",
            "Wischertest fehlgeschlagen: " + result.stderr)
    report["wischerskript"] = result.stdout.strip()
    result = run_command('luajit', Path(__file__).with_name('check_drive.lua'),
                         Path(__file__).with_name(drive.SCRIPT))
    require(result.returncode == 0 and result.stdout.strip() == "Antriebstest OK",
            "Antriebstest fehlgeschlagen: " + result.stderr)
    report["antriebsskript"] = result.stdout.strip()
    notices = Counter(f"Lua-Skript nicht ausgeführt oder geprüft: {name}"
                      for name in (wipe.SCRIPT,drive.SCRIPT))
    # Feldwerk follows XML paths only. The LuaJIT test checks the actual
    # overlay path and UVs, and the archive check compares the atlas bytes.
    notices[f"Zusätzliche Datei ohne erkannten Verweis: {drive.HUD}"] = 1
    notices[f"Zusätzliche Datei ohne erkannten Verweis: {identity.BRAND_ICON}"] = 1
    require(not (Counter(map(str, mod["warnings"])) - notices), "Feldwerk mod-check meldet unerwartete Warnungen")

    cases = report["faelle"] = []
    baseline = None
    for wheel in range(1, len(WHEELS)+1):
        for motor, (number, hp, total) in enumerate(ENGINES, 1):
            after = feldwerk(app, "vehicle", candidate, VEHICLE, "--appearance", "--nodes",
                            "--steps", str(STEPS), "--config", str(wheel), "--option", f"motor={motor}")
            case = f"Rad {wheel}, Motor {motor}"
            require(after["name"] == "R3D-trac" and after["brand"] == "TRIORD"
                    and after["schema"]["vehicle_type"] == wipe.TYPE, f"{case}: Fahrzeugkennung")
            require(after["schema"]["mappings"] == mappings, f"{case}: XML- und Feldwerk-Zuordnungen")
            check_physics(after, wheel, case, require)
            if baseline is None:
                baseline = after["configurations"]
                check_resolved_wheels(baseline, mappings, require)
                report["physikhinweise"] = after["physics"]["warnings"]
                report["knotenzuordnungen_kandidat"] = len(mappings)
            require(after["configurations"] == baseline, f"{case}: Radsätze abhängig von Auswahl")
            current = after["appearance"]["groups"]["motor"]
            require(current["index"] == motor and current["default"] == 1 and len(current["options"]) == 4,
                    f"{case}: aktive oder Standard-Motoroption stimmt nicht")
            engine = current["options"][motor - 1]
            require(after["price"] == ENGINES[0][2] and after["price"] + engine["price"] == total
                    and engine["name"] == "R3D-trac" + number, f"{case}: Modellname und Gesamtpreis")
            require(engine["selectable"] and engine["index"] == motor, f"{case}: Motoroption nicht auswählbar")
            values = engine["motor"]
            require(values["hp"] == hp and (values["max_forward_speed"], values["max_backward_speed"]) == (65,22)
                    and (values["min_rpm"], values["max_rpm"]) == (850,2200)
                    and math.isclose(values["torque_scale"], float(torque_scale(hp)), abs_tol=1e-6),
                    f"{case}: Motordaten in Feldwerk")
            for code, _, _ in ENGINES:
                badge = after["appearance"]["nodes"][str(mappings["r3dTyp"+code])]
                require(badge["name"] == "FW_Typ"+code and badge["visible"] == (number==code),
                        f"{case}: sichtbares Typenschild {code}")
            cases.append({
                "radindex": wheel, "radsatz": after["configurations"][wheel - 1]["name"],
                "motorindex": motor, "motorname": engine["name"], "ps": values["hp"],
                "preis_mit_motor": after["price"] + engine["price"],
                "torque_scale": float(f"{values['torque_scale']:.3f}"),
                "kmh_vorwaerts": values["max_forward_speed"],
                "kmh_rueckwaerts": values["max_backward_speed"],
                "physikschritte": after["physics"]["steps"],
                "radkollider": after["physics"]["wheel_colliders"],
                "unaufgeloeste_referenzen": after["physics"]["unresolved_references"],
            })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefab", type=Path, help="OM366.zip")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.report.resolve() in {args.prefab.resolve(), args.candidate.resolve()}:
        parser.error("Die Berichtsdatei muss einen eigenen Pfad haben.")
    errors = []

    def require(condition, message):
        if not condition and message not in errors:
            errors.append(message)

    require(args.candidate.name == "FS25_R3DTrac.zip", "Falsche Modkennung")
    report = {"prefab": str(args.prefab), "kandidat": str(args.candidate), "fehler": errors}
    try:
        app = os.environ["FW"]
        data = Path(os.environ["FELDWERK_DATA"])
        report["sha256_prefab"] = digest(args.prefab)
        report["sha256_kandidat"] = digest(args.candidate)
        with (ZipFile(args.candidate) as candidate,
              tempfile.TemporaryDirectory(prefix="trac320-check-") as directory):
            candidate_names = check_archive(candidate, require)
            for name in ("modDesc.xml", VEHICLE, SCENE, sound.XML):
                require(name in candidate_names, f"ZIP-Datei fehlt: {name}")
            after = ET.fromstring(candidate.read(VEHICLE))
            desc = ET.fromstring(candidate.read("modDesc.xml"))
            require(b"R3D-trac 320" not in candidate.read("modDesc.xml"),
                    "Modtitel, Autoren oder Beschreibung enthalten noch den alten Namen")
            brand, = desc.findall("brands/brand")
            require(brand.get("image") == identity.BRAND_ICON and brand.get("name") == "TRIORD"
                    and identity.BRAND_ICON in candidate_names, "TRIORD-Shoplogo fehlt")
            registration=ET.Element("modDesc")
            ET.SubElement(registration,"l10n")
            wipe.register(registration)
            drive.register(registration)
            require(all(tree(desc.find(n.tag))==tree(n) and len(desc.findall(n.tag))==1
                        for n in registration if n.tag!="l10n")
                    and all(tree(desc.find(f"l10n/text[@name='{n.get('name')}']"))==tree(n)
                            for n in registration.find("l10n"))
                    and desc.find("extraSourceFiles") is None and
                    {n for n in candidate_names if n.lower().endswith(".lua")}=={wipe.SCRIPT,drive.SCRIPT},
                    "Abweichende Registrierung von Regensteuerung oder Antrieb")
            from io import BytesIO
            atlas=BytesIO()
            drive.hud_atlas().save(atlas,format="DDS",pixel_format="DXT5")
            require(candidate.read(drive.HUD)==atlas.getvalue(),"Abweichende Antriebsanzeige")
            # Test the decoded alpha too. A matching atlas generator and ZIP
            # would otherwise pass even with an opaque background or cutout.
            from PIL import Image
            with Image.open(BytesIO(candidate.read(drive.HUD))) as decoded:
                alpha = decoded.getchannel("A")
                for cell in range(16):
                    if cell == 14:  # swatches sampled by the two bar overlays
                        continue
                    x, y = (cell%4)*512, (cell//4)*256
                    require(alpha.getpixel((x+260,y+160)) == 128,
                            f"Abweichende HUD-Deckkraft in Feld {cell}")
                    require(all(alpha.getpixel((x+dx,y+dy)) == 0
                                for dx,dy in ((492,80),(460,140),(435,214))),
                            f"HUD verdeckt den Tacho in Feld {cell}")
                    # Check both axle beams and the shaft after DXT5 compression.
                    # The automatic hill-lock cells also represent active 4WD.
                    awd = cell%2 == 1 or cell in (4,6,12)
                    for dx,dy in ((49,123),(49,198),(74,150),(74,168)):
                        r,g,b,_ = decoded.getpixel((x+dx,y+dy))
                        green = g > r+15 and g > b+70
                        require(green == awd, f"Falsche Allradfarbe in HUD-Feld {cell}")
            for part in (wipe.SHADER,wipe.SCRIPT,drive.SCRIPT):
                require(candidate.read(part)==Path(__file__).with_name(part).read_bytes(), "Abweichende Datei "+part)
            require(desc.findtext("version") == identity.VERSION and desc.findtext("author") == "R3D42" and
                    all(s.encode() in candidate.read(sound.XML) for s in sound.AUTHOR.split(" / ")),
                    "Version oder Sound-Credits fehlen")
            require(desc.findtext("iconFilename")==identity.BADGE and after.findtext("storeData/image")==identity.SHOP,
                    "Falsche Vorschaubilder")
            legacy = re.compile(r"rossn|fas+t+rac|jcb|icon|(?<![.0-9])4220(?![0-9])|module(?:frame|joint)|moduelframe|agricultureFrame|design9|fwRear|fwDeck|fwOpen",re.I)
            for name in candidate_names:
                require(not legacy.search(name), "Alter Dateiname: "+name)
                if name.endswith((".xml",".i3d")):
                    raw = candidate.read(name).decode()
                    if name=="modDesc.xml":
                        raw = raw.replace('iconFilename','')
                    require(not legacy.search(raw), "Alte Bezeichnung: "+name)
            report["om366"] = check_sound(app, args.prefab, candidate,
                                          after, Path(directory), require)
            lights = after.findall("lights/defaultLights/defaultLight[@node='r3dLowLamps']")
            require(len(lights) == 1 and lights[0].get("lightTypes") == "0 3"
                    and lights[0].get("toggleVisibility") == "true"
                    and lights[0].get("isBottomLight") == "true", "Fahrlicht-Schaltung")
            beam = after.find("lights/realLights/high/light[@node='frontLightHighBottom']")
            require(beam is not None and beam.get("lightTypes") == "0"
                    and beam.get("excludedLightTypes") == "2 3" and beam.get("isBottomLight") == "true",
                    "Unterer Abblendlichtkegel")
            for side in ("Left", "Right"):
                location = f"lights/sharedLight[@linkNode='worklightLower{side}']"
                lamp = after.find(location)
                require(lamp is not None and lamp.get("lightTypes")=="2"
                        and lamp.get("filename")=="$data/shared/assets/lights/hella/hellaWorkingLight01.xml"
                        and lamp.find("rotationNode").get("rotation")=="-10 0 0", "Runde Arbeitsleuchte " + side)
            require(ET.fromstring(candidate.read(sound.XML)).find("honk/sound[@template='honkTruck']") is not None,
                    "Serienhupe fehlt")
            scene = ET.fromstring(candidate.read(SCENE))
            check_equipment(after, desc, scene, require)
            textures = {str(PurePosixPath(f.get("filename")).with_suffix(".dds"))
                        for f in scene.find("Files") if f.get("filename").startswith("textures/")}
            require(textures == {name for name in candidate_names if name.startswith("textures/")},
                    "Ungenutzte oder fehlende Texturdateien")

            lens = scene.find(".//Shape[@name='Fahrlicht_litLens']")
            material = scene.find("Materials/Material[@name='fw_litLens']")
            require(lens is not None and lens.get("visibility") == "false" and material is not None
                    and lens.get("materialIds") == material.get("materialId") and material.get("emissiveColor"),
                    "Leuchtflächen der unteren Scheinwerfer")
            for beam in ("frontLightHighBottom", "highBeamHighBottom"):
                node = scene.find(f".//Light[@name='{beam}']")
                require(node is not None and node.get("translation") == "0.596 1.143 2.608"
                        and node.find("Light").get("translation") == "-1.192 0 0", "Lichtposition " + beam)
            require(after.find("dynamicallyLoadedParts") is None, "Überflüssige dynamisch geladene Teile")
            check_vehicle_xml(after, require)
            mappings = check_mappings(after, scene, require)
            report["torque_scale_320"] = torque_scale(320)
            xsd, missing, count = inspect_xml(candidate, candidate_names, data, Path(directory))
            report["dateireferenzen"] = {"kandidat": count, "unaufgeloest": dict(missing)}
            require(not missing, f"Unaufgelöste Dateiverweise: {dict(missing)}")
            report["xsd"] = {}
            for name, warnings in xsd.items():
                report["xsd"][name] = dict(warnings)
                require(not warnings, f"XSD-Fehler in {name}: {dict(warnings)}")
        check_feldwerk(app, args.candidate, mappings, require, report)
        require(digest(args.prefab) == report["sha256_prefab"], "OM366-Prefab wurde verändert")
        require(digest(args.candidate) == report["sha256_kandidat"], "Kandidaten-ZIP wurde verändert")
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, BadZipFile, ET.ParseError,
            subprocess.SubprocessError) as error:
        errors.append(str(error))
    report["bestanden"] = not errors
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{'Bestanden' if report['bestanden'] else 'Fehlgeschlagen'}: "
          f"{len(report.get('faelle', []))} Rad-/Motor-Kombinationen; {args.report}")
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
