"""Orthographic comparison of all four pressed hood panels from the Feldwerk exports."""
import bpy, json, sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from geometry import COLORS
from paint import EXTRA
COLORS.update(EXTRA)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=6
sc.cycles.use_denoising=True
sc.world=bpy.data.worlds.new('Studio')
sc.world.color=(.5,.55,.6)
sc.render.resolution_x=1728
sc.render.resolution_y=546
sc.render.resolution_percentage=100
sc.render.filepath=str(Path('Motoren.png').resolve())
mats={}
def mat(name):
    if name not in mats:
        m=bpy.data.materials.new(name)
        if not m.use_nodes:
            m.use_nodes=True
        b=m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value=(*COLORS[name],1)
        b.inputs['Roughness'].default_value=.35
        b.inputs['Metallic'].default_value=.72 if name in ['silver','thistle'] else .12
        mats[name]=m
    return mats[name]
meshes=json.load(open('meshes.json'))
colors=json.load(open('paint.json'))
for code,paint,xoff,zoff in [('180',0,-.69,.215),('210',1,.69,.215),('235',1,-.69,-.215),('320',2,.69,-.215)]:
    for key,(n,mats0) in meshes.items():
        if not (n.startswith('Typ'+code+'_') or n.split('_paint')[0] in {'Motorhaube_lime','Motorhaube_red','Motorhaube_letter','Motorhaube_grey','Motorhaube_grey_20000'}): continue
        vs=[]
        fs=[]
        for line in Path('obj',key+'.obj').read_text().splitlines():
            if line.startswith('v '):vs.append(tuple(map(float,line.split()[1:])))
            if line.startswith('f '):
                f=[int(t.split('/')[0])-1 for t in line.split()[1:]]
                if all(.4449<=vs[i][0]<=.4571 and .79<=vs[i][2]<2.25 and 1.487<=vs[i][1]<2.044 for i in f):fs.append(f)
        if not fs: continue
        # Crop the plain outer margins of the pressed sheet for this comparison only.
        verts=[(xoff+max(-.678,min(.678,1.493-z)),.445-x,zoff+max(-.204,min(.204,y-1.752+.016*(z-1.493)))) for x,y,z in vs]
        mesh=bpy.data.meshes.new(code+n)
        mesh.from_pydata(verts,[],fs)
        col=colors[n][paint] if n in colors else mats0[0]
        mesh.materials.append(mat(col.removeprefix('fw_')))
        sc.collection.objects.link(bpy.data.objects.new(code+n,mesh))
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,.06,0))
base=bpy.context.object
base.dimensions=(4,.10,2)
base.data.materials.append(mat('black'))
for pos,energy,size in [((-2,-2.5,3),220,2.4),((1,-1.7,-2),85,1.5)]:
    bpy.ops.object.light_add(type='AREA',location=pos)
    o=bpy.context.object
    o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    o.data.energy=energy
    o.data.shape='DISK'
    o.data.size=size
bpy.ops.object.camera_add(location=(0,-6,0))
cam=sc.camera=bpy.context.object
cam.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=2.78
bpy.ops.render.render(write_still=True)
