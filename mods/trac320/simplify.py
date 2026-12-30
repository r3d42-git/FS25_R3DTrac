"""Remove accessory-specific controls and meshes after the editor has split the cab."""
from pathlib import Path

def paths(group, prefix=''):
    for index, obj in enumerate(group):
        path = str(index)+'>' if not prefix else prefix+('' if prefix.endswith('>') else '|')+str(index)
        yield path, obj.get('nodeId')
        yield from paths(obj, path)



def strip_resources(model, folder):
    materials = model.find('Materials')
    ids = {i for obj in model.find('Scene').iter('Shape') for i in obj.get('materialIds','').split(',') if i}
    materials[:] = [m for m in materials if m.get('materialId') in ids]
    assert ids == {m.get('materialId') for m in materials}
    files = model.find('Files')
    needed = {obj.get(k) for section in model.getroot() if section is not files
              for obj in section.iter() for k in ('fileId','customShaderId') if k in obj.attrib}
    local = {item.get('filename') for item in files if item.get('filename').startswith('textures/')}
    files[:] = [item for item in files if item.get('fileId') in needed]
    assert needed == {item.get('fileId') for item in files}
    live = {item.get('filename') for item in files}
    for path in local - live:
        assert Path(path).parent == Path('textures')
        (folder/path).with_suffix('.dds').unlink()
