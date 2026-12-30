"""Model designations follow the motor option, independently of the paint preset."""
from xml.etree import ElementTree as ET

NUMBERS = ('180','210','235','320')


def badges(root,model):
    chassis = model.find('Scene')[0][0]
    mappings = root.find('i3dMappings')
    for index,number in enumerate(NUMBERS):
        group = chassis.find(f"TransformGroup[@name='FW_Typ{number}']")
        assert group is not None
        group.set('visibility','true' if index == 0 else 'false')
        ET.SubElement(mappings,'i3dMapping',id='r3dTyp'+number,
                      node=f'0>0|{list(chassis).index(group)}')
