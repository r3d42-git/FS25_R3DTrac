"""Mount six shared LS25 amber flashers on the R3D body."""
from copy import deepcopy
from pathlib import Path
from shutil import copyfile

LIGHT = 'r3dStrobe.xml'
# The shared lens faces local +Y. Roll the front units so the spot aims
# downwards, like the rear pair. Only the rubber spacers change thickness.
MOUNTS = (
    ( .95, 1.9555,  .857, '90 0 180', 1),
    (-.95, 1.9555,  .857, '90 0 180', 1),
    (-.188, 1.344, 2.590, '90 0 180', 1),
    ( .188, 1.344, 2.590, '90 0 180', 1),
    ( 1.277, 1.685, -2.086, '-90 0 0', 2.8),
    (-1.277, 1.685, -2.086, '-90 0 0', 2.8),
)


def build(g):
    g.part('Blitzersockel')
    g.box('rubber',(0,-.005,0),(.130,.010,.044),.003)


def install(scene, folder):
    copyfile(Path(__file__).with_name(LIGHT), folder/LIGHT)
    chassis=scene[0][0]
    template=chassis.find("TransformGroup[@name='FW_Blitzersockel']")
    pad,=template
    new_id=max(int(n.get('nodeId','0')) for n in scene.iter())+1
    chassis.remove(template)
    for i,(x,y,z,rotation,depth) in enumerate(MOUNTS,1):
        key=f'beaconStrobe{i}'
        mount=scene.find(f".//TransformGroup[@name='{key}']")
        mount.attrib.update(translation=f'{x} {y} {z}',rotation=rotation)
        base=deepcopy(pad)
        base.attrib.update(name=f'Blitzersockel{i}',nodeId=str(new_id+i),scale=f'1 {depth} 1')
        mount.append(base)
