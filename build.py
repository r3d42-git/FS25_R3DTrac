"""Pack the R3D-trac with the integrated art and sound from a matching release."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
MOD = ROOT / "mod"
SOURCE = ROOT / "mods/trac320"
OUT = ROOT / "build/FS25_R3DTrac.zip"


def build(resources):
    if resources.resolve() == OUT.resolve():
        raise ValueError("Keep the input archive outside the build directory")
    files = {}
    for path in MOD.rglob("*"):
        name = path.relative_to(MOD)
        if any(part.startswith(".") for part in name.parts):
            continue
        if path.is_symlink():
            raise ValueError(f"Unexpected link: {name}")
        if path.is_dir():
            continue
        if path.suffix not in {".xml", ".i3d", ".dds"}:
            raise ValueError(f"Unexpected file: {name}")
        files[name.as_posix()] = path.read_bytes()
    for name in ("R3DDrive.lua", "R3DWipe.lua", "r3dStrobe.xml", "r3dWipeShader.xml"):
        files[name] = (SOURCE / name).read_bytes()

    manifest = json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))
    with ZipFile(resources) as archive:
        for name, digest in manifest.items():
            info = archive.getinfo(name)
            if info.file_size > 64 * 1024**2 or name in files:
                raise ValueError(name)
            data = archive.read(info)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected resource version: {name}")
            files[name] = data

    xml = {k: ET.fromstring(v) for k, v in files.items() if k.endswith((".xml", ".i3d"))}
    desc = xml["modDesc.xml"]
    multiplayer, = desc.findall("multiplayer")
    if multiplayer.get("supported") != "false":
        raise ValueError("R3D-trac is single-player only")
    brand, = desc.findall("brands/brand")
    if (desc.findtext("author") != "R3D42" or brand.get("name") != "TRIORD"
            or brand.get("title") != "TRIORD" or brand.get("image") != "brand_triord.dds"
            or not files[brand.get("image")].startswith(b"DDS ")):
        raise ValueError("Invalid TRIORD registration")
    required = {desc.findtext("iconFilename")}
    required.update(n.attrib["filename"] for n in desc.findall("specializations/specialization"))
    for item in desc.findall("storeItems/storeItem"):
        vehicle = xml[item.attrib["xmlFilename"]]
        if vehicle.findtext("storeData/brand") != "TRIORD":
            raise ValueError(item.attrib["xmlFilename"])
        scene = xml[vehicle.findtext("base/filename")]
        required.add(scene.find("Shapes").attrib["externalShapesFile"])
        model = scene
        if not files["triordEmaille_diffuse.dds"].startswith(b"DDS "):
            raise ValueError("Missing TRIORD enamel texture")
        for side in ("L", "R"):
            badge, = model.findall(f"Scene//Shape[@name='TRIORD_{side}']")
            if badge.get("collision") != "false":
                raise ValueError("TRIORD badges must not have collision")
        required.update(n.attrib["filename"].removesuffix(".png") + (".dds" if n.attrib["filename"].endswith(".png") else "") for n in scene.findall("Files/File")
                        if not n.attrib["filename"].startswith("$"))
        sounds = xml[vehicle.find("base/sounds").attrib["filename"]]
        required.update(n.attrib["file"] for n in sounds.iter() if n.get("file", "").startswith("sounds/"))
    if required - files.keys():
        raise ValueError(f"Missing files: {required - files.keys()}")
    OUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        package = Path(tmp) / OUT.name
        with ZipFile(package, "w") as archive:
            for name, data in sorted(files.items()):
                entry = ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(package) as archive:
            if archive.testzip() is not None or any(archive.read(k) != v for k, v in files.items()):
                raise ValueError("ZIP verification failed")
        package.replace(OUT)
    print(desc.findtext("version"), hashlib.sha256(OUT.read_bytes()).hexdigest(), OUT.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resources", type=Path, help="FS25_R3DTrac.zip from the matching v1.1.0 release")
    build(parser.parse_args().resources)
