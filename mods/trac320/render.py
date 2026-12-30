"""Blender studio views, approximating the in-game shaders with flat material colours."""
import json
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
import os
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from geometry import COLORS
import lamps  # register the lens materials
import mirrors  # register the opaque inserts
import cockpit
import dashlight
import seat
from paint import EXTRA, RIM_KEYS, PACKAGE
# Some indicator inks are registered only when building the geometry.
for ink in ET.parse('Aufbau.i3d').find('Materials'):
    COLORS.setdefault(ink.get('name').removeprefix('fw_'),
                      tuple(map(float,ink.get('diffuseColor').split())))
COLORS.update(EXTRA,rimWhite=(.9157,)*3,rimEcru=(.9473,.8228,.5089),rimThistle=(.7485,.7286,.4905),cabLeft=(.018,.16,.036),cabRight=(.018,.16,.036))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=6 if os.getenv('PROOF') else 16
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.world=bpy.data.worlds.new('Studio')
scene.world.color=(.65,.71,.83)
cache={}
COLORS.update(mirror=(.62,.70,.75),yellow=(.98,.49,.015),floor=(.338,.38,.391),tire=(.022,.025,.026))
def material(name):
    if name in cache:
        return cache[name]
    mat=bpy.data.materials.new(name)
    if not mat.use_nodes:
        mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    if name.startswith('fw_'):
        key=name[3:]
    elif name in COLORS:
        key=name
    elif name=='mirror_mat':
        key='mirror'
    elif 'chrome' in name or 'silver' in name or 'mirror_' in name:
        key='steel'
    elif 'glasswindow' in name.lower():
        key='glass'
    elif 'glass' in name.lower():
        key='lamp'
    elif 'Red' in name:
        key='red'
    elif 'fabric' in name:
        key='grey'
    else:
        key='rubber'
    shader.inputs['Base Color'].default_value=(*COLORS[key][:3],1)
    shader.inputs['Roughness'].default_value=dict(tire=.68,rubber=.55,glass=.075,lime=.27,pine=.28,silver=.21).get(key,.36)
    shader.inputs['Metallic'].default_value=.65 if key in ['silver','steel'] else .1
    if key=='dialGlass':
        shader.inputs['Alpha'].default_value=COLORS[key][3]
        shader.inputs['Roughness'].default_value=.08
    if key=='glass':
        shader.inputs['Alpha'].default_value=.14
    if key in ('opticGlass','amberGlass','rubyGlass'):
        shader.inputs['Alpha'].default_value=COLORS[key][3]
        shader.inputs['Roughness'].default_value=.08
    if key in ('mirror','opticChrome','opticBright','opticShade'):
        shader.inputs['Metallic'].default_value=.92
        shader.inputs['Roughness'].default_value=.045 if key=='mirror' else .23
    if key in ('litTop','litAux'):
        import halogen
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str((Path(PACKAGE)/(halogen.MAP+'.dds')).resolve()),check_existing=True)
        mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=4
        shader.inputs['Base Color'].default_value=(.06,.06,.06,1)
    if key in ('litTail','litBrake','litTurnLeft','litTurnRight'):
        shader.inputs['Emission Color'].default_value=(*COLORS[key][:3],1)
        shader.inputs['Emission Strength'].default_value=2 if key=='litTail' else 6
    if key in ('amberFlash','rubyFlash','backing'):
        shader.inputs['Metallic'].default_value=.86 if key=='backing' else .5
        shader.inputs['Roughness'].default_value=.16
    if key in ('red','amber','ruby','rubyShade','amberShade'):
        shader.inputs['Roughness'].default_value=.19
    cache[name]=mat
    if key in ['thistle','rimThistle','forest','jet','graphite','tracRed','cream','rimEcru','municipal','blue','rimWhite']:
        shader.inputs['Roughness'].default_value=.255
        shader.inputs['Metallic'].default_value=.86 if key in ('thistle','rimThistle') else .05
    return mat

def mesh(key,label,mats,scale=(1,1,1),offset=(0,0,0),side=1):
    vs,fs,slots=[],[],[]
    lens=label in ('Leuchten_litTop','Leuchten_litAux')
    uv=[]
    slot=0
    for line in Path('obj',key+'.obj').read_text().splitlines():
        if line.startswith('v '):
            x,y,z=[float(a)*s for a,s in zip(line.split()[1:],scale)]
            vs.append((side*x+offset[0],-z-offset[2],y+offset[1]))
        elif lens and line.startswith('vt '):
            uv.append(tuple(map(float,line.split()[1:3])))
        elif line.startswith('usemtl '):
            slot=int(line[-3:])
        elif line.startswith('f '):
            fs.append([int(a.split('/')[0])-1 for a in line.split()[1:]][::side])
            slots.append(slot)
    geom=bpy.data.meshes.new(label)
    geom.from_pydata(vs,[],fs)
    if lens:
        assert len(uv)==len(vs)
        layer=geom.uv_layers.new()
        for loop in geom.loops:
            layer.data[loop.index].uv=uv[loop.vertex_index]
    if label.startswith(('Fahrersitz_seat','Handrad_','Beifahrersitz_seat','Seitenpult_seat')):
        normals=[]
        for line in Path('obj',key+'.obj').read_text().splitlines():
            if line.startswith('vn '):
                x,y,z=map(float,line.split()[1:4])
                normals.append((x,-z,y))
        assert len(normals)==len(vs)
        for face in geom.polygons:
            face.use_smooth=True
        geom.normals_split_custom_set_from_vertices(normals)
    for name in mats:
        geom.materials.append(material(name))
    if len(mats)>1:
        geom.polygons.foreach_set('material_index',slots)
    obj=bpy.data.objects.new(label,geom)
    scene.collection.objects.link(obj)
    return obj

for key,(label,mats) in json.loads(Path('meshes.json').read_text()).items():
    if label in ('r3dDrive4WD','r3dDriveFront','r3dDriveRear'):
        # Dedicated indicator lenses start hidden over the dark backing.
        continue
    obj=mesh(key,label,mats)
    if label.startswith('Leuchten_litTurn'):
        shader=obj.data.materials[0].node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(.78,.19,.008,1)
        shader.inputs['Emission Strength'].default_value=0
    elif label.startswith('Leuchten_lit'):
        obj.hide_render=True
        obj.hide_viewport=True
for side in [-1,1]:
    for z in [1.494,-1.494]:
        offset=(side*1,.808,z)
        mesh('tire','TM800',['tire'],offset=offset,side=side)
        mesh('outer','Felge',['lime'],(.4064,.8636,.8636),offset,side)
        mesh('inner','Scheibe',['lime'],(.4064,.8636,.8636),offset,side)
        mesh('hub','Nabe',['steel','grey'],(.30,.33,.33),offset,side)
bpy.ops.mesh.primitive_plane_add(size=1500,location=(0,0,-.001))
floor=bpy.context.object
floor.data.materials.append(material('floor'))
target=Vector((0,-.13,1.49))
def aim(obj,location):
    obj.location=location
    obj.rotation_euler=(target-Vector(location)).to_track_quat('-Z','Y').to_euler()
for pos,energy,size,color in [((4,-4,8),900,5,(1,.93,.8)),((-4,-5,4),460,4,(.79,.9,1)),
                              ((-3,4,7),1100,4,(1,.96,.89))]:
    bpy.ops.object.light_add(type='AREA')
    light=bpy.context.object
    light.data.energy=energy
    light.data.shape='DISK'
    light.data.size=size
    light.data.color=color
    aim(light,pos)
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
def render(name,pos,lens,w,h):
    if os.getenv('R3D_LIGHTS_ONLY') and name not in {'store','icon','KonsoleAus','KonsoleFahrlicht','KonsoleFernlicht','Front'}:
        return
    if os.getenv('R3D_SHOP_ONLY') and name not in {'store','icon','CremeRot','CremeRotHeck','Kommunal','KommunalHeck','Blau','BlauHeck','Kennzeichen'}:
        return
    if os.getenv('CAB_PROOF') and name not in {'Cockpit','Instrumente','Fahrersitz','Beifahrer','Seitenpult','Nacht','Einstiege','Silberdistel'}:
        return
    if os.getenv('BLINK_PROOF') and name not in {'Blinker','BlinkerAktiv','RuecklichtAktiv'}:
        return
    if os.getenv('CONSOLE_PROOF') and not name.startswith('Konsole'):
        return
    if os.getenv('GLASS_PROOF') and name not in {'Ruecklicht','RuecklichtAktiv','Spiegel','SpiegelOhneReflexion'}:
        return
    aim(cam,pos)
    cam.data.lens=lens
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(Path(name+'.png').resolve())
    bpy.ops.render.render(write_still=True)

proof=os.getenv('PROOF')
w=900 if proof else 1600
paints=json.loads(Path('paint.json').read_text())
def paint(index):
    for name,colours in paints.items():
        scene.objects[name].data.materials[0]=material(colours[index])
    for ob in scene.objects:
        if ob.name.startswith(('Felge','Scheibe')):
            ob.data.materials[0]=material(RIM_KEYS[index])

def engine(number):
    for ob in scene.objects:
        if ob.name.startswith('Typ'):
            ob.hide_viewport=ob.hide_render=not ob.name.startswith('Typ'+number+'_')

engine('320')
paint(1)
# Studio fill through the cab for interior previews only.
cab_lights=[]
for pos,energy,size in [((.55,.40,2.68),12,.64),((-.59,.29,2.26),6,.46)]:
    bpy.ops.object.light_add(type='AREA')
    fill=bpy.context.object
    fill.data.energy=energy
    fill.data.shape='DISK'
    fill.data.size=size
    target=Vector((0,-.15,2.19))
    aim(fill,pos)
    cab_lights.append(fill)
target=Vector((0,-.214,2.231))
render('Cockpit',(0,.468,2.742),28,1580,910)
target=Vector((0,-.348,2.188))
render('Instrumente',(.01,.187,2.528),36,1500,820)
target=Vector((.03,.319,2.035))
render('Fahrersitz',(.765,-.49,2.57),30,1440,1080)
target=Vector((.54,.29,1.97))
render('Beifahrer',(.105,-.395,2.547),33,1360,960)
target=Vector((-.424,.076,2.146))
render('Seitenpult',(-.08,.385,2.682),36,1450,980)
target=Vector((.758,-.061,1.482))
render('Einstiege',(.48,-.10,1.993),38,1050,760)
# Render the actual switched surfaces in a dim studio. Only the left
# arrow and dipped beam are active for this illustration.
if not proof or os.getenv('CAB_PROOF'):
    model=ET.parse(Path(PACKAGE)/'r3dTrac.i3d')
    for item in model.find('Scene').iter('Shape'):
        name=item.get('name','')
        if not (name.startswith('r3dGlow') or name=='Kontrolle_cabDipped'):
            continue
        path=Path('obj',item.get('nodeId')+'.obj')
        rgba=model.find("Materials/Material[@materialId='"+item.get('materialIds')+"']").get('emissiveColor')
        COLORS[name]=(.009,.005,.002)
        ob=mesh(path.stem,name,[name])
        sh=ob.data.materials[0].node_tree.nodes.get('Principled BSDF')
        sh.inputs['Emission Color'].default_value=tuple(map(float,rgba.split()))
        sh.inputs['Emission Strength'].default_value=1
    led=material('fw_cabLeft').node_tree.nodes.get('Principled BSDF')
    led.inputs['Emission Color'].default_value=(.038,1,.104,1)
    led.inputs['Emission Strength'].default_value=1.8
    original=tuple(scene.world.color)
    scene.world.color=(.003,.005,.011)
    energies={ob:ob.data.energy for ob in scene.objects if ob.type=='LIGHT'}
    for ob,power in energies.items():
        ob.data.energy=power*.06
    target=Vector((0,-.224,2.23))
    render('Nacht',(0,.468,2.742),37,1536,940)
    led.inputs['Emission Strength'].default_value=0
    for ob,power in energies.items():
        ob.data.energy=power
    scene.world.color=original
    for ob in scene.objects:
        if ob.name.startswith('r3dGlow') or ob.name=='Kontrolle_cabDipped':
            ob.hide_render=True
            ob.hide_viewport=True
for fill in cab_lights:
    fill.hide_render=True
target=Vector((1.203,-.933,2.112))
signal=scene.objects['Leuchten_litTurnLeft'].data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
render('Blinker',(1.622,-1.566,2.214),66,1000,620)
signal.default_value=6
render('BlinkerAktiv',(1.622,-1.566,2.214),66,1000,620)
signal.default_value=0
target=Vector((1.056,-.91,2.107))
inner, outer = [scene.objects['Leuchten_lit'+k] for k in ('Top','Aux')]
for name, driving, auxiliary in [('KonsoleAus',False,False), ('KonsoleFahrlicht',True,False),
                                  ('KonsoleFernlicht',True,True)]:
    inner.hide_render=not driving
    outer.hide_render=not auxiliary
    render(name,(1.18,-2.36,2.15),62,900,450)
inner.hide_render=outer.hide_render=True
target=Vector((0,.04,2.94))
render('Dach',(2.95,-2.62,5.92),69,w,int(w*.72))
target=Vector((0,.812,2.863))
render('Heckschrift',(.38,4.14,3.184),56,w,int(w*.42))
target=Vector((1.015,2.128,1.53))
render('Ruecklicht',(1.582,3.87,1.814),62,w,int(w*.68))
# Studio illustration of the actual switched surfaces behind the lenses.
indicators=[scene.objects['Leuchten_lit'+k] for k in ('Tail','Brake')]
for obj in indicators:
    obj.hide_render=False
signal.default_value=6
render('RuecklichtAktiv',(1.582,3.87,1.814),62,w,int(w*.68))
signal.default_value=0
for obj in indicators:
    obj.hide_render=True
target=Vector((1.076,-.691,2.469))
render('Spiegel',(2.001,.676,2.64),62,w,int(w*.8))
# Exercise the exterior fallback with both native reflective faces absent.
glasses=[scene.objects['decalMirror'+side+'Big'] for side in ('Left','Right')]
for glass in glasses:
    glass.hide_render=True
target=Vector((1.10,-.66,2.485))
render('SpiegelOhneReflexion',(1.25,1.12,2.54),68,w,int(w*.75))
for glass in glasses:
    glass.hide_render=False
target=Vector((0,-.13,1.49))
render('Silberdistel',(8.5,-8.7,4.55),64,w,int(w*.675))
render('Profil',(-12.4,-1.34,3.43),64,w,int(w*.675))
target=Vector((.445,-1.493,1.757))
# Each side reads from left to right. Show all engine badges at shop scale.
for code,finish,side in [('180',0,1),('210',2,-1),('235',1,-1),('320',1,1)]:
    paint(finish)
    engine(code)
    target=Vector((.445*side,-1.493,1.757))
    render('Schriftzug'+code if code!='320' else 'Schriftzug',
           (3.11*side,-2.08,2.185),56,w,int(w*.41))
target=Vector((0,-2.20,1.508))
render('Front',(1.83,-5.27,1.985),56,w,int(w*.7))
target=Vector((0,-2.61,1.690))
render('Triquetta',(.11,-4.18,1.805),76,w,int(w*.675))
target=Vector((0,-.13,1.49))
paint(2)
render('Schwarz',(8.5,-8.7,4.55),64,w,int(w*.675))
paint(3)
render('CremeRot',(8.5,-8.7,4.55),64,w,int(w*.675))
render('CremeRotHeck',(-8.2,8.35,4.8),63,w,int(w*.675))
paint(4)
render('Kommunal',(8.5,-8.7,4.55),64,w,int(w*.675))
render('KommunalHeck',(-8.2,8.35,4.8),63,w,int(w*.675))
paint(5)
render('BlauHeck',(8.2,8.35,4.8),63,w,int(w*.675))
if not proof:
    # Preview only. The map generates its own front plate in the game.
    anchor=ET.parse(Path(PACKAGE)/'r3dTrac.i3d').find(".//*[@name='licensePlateFront']")
    x,h,z=map(float,anchor.get('translation').split())
    sample=[]
    for mat,width,height,depth in [('black',.314,.164,.006),('white',.30,.15,.012)]:
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,-z-depth,h))
        plate=bpy.context.object
        plate.dimensions=(width,.009,height)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bevel=plate.modifiers.new('Rand','BEVEL')
        bevel.width=.004
        bevel.segments=3
        plate.data.materials.append(material(mat))
        sample.append(plate)
    bpy.ops.object.text_add(location=(x,-z-.017,h),rotation=(1.570796327,0,0))
    text=bpy.context.object
    text.data.body='R3D 320'
    text.data.align_x=text.data.align_y='CENTER'
    text.data.size=.068
    text.data.materials.append(material('black'))
    render('Blau',(-8.5,-8.7,4.55),64,w,int(w*.675))
    target=Vector((x,-z,2.25))
    render('Kennzeichen',(-1.68,-3.15,2.57),60,1200,820)
    for ob in sample+[text]:
        bpy.data.objects.remove(ob,do_unlink=True)
    target=Vector((0,-.13,1.49))
else:
    render('Blau',(-8.5,-8.7,4.55),64,w,int(w*.675))
paint(0)
render('Trac320',(8.5,-8.7,4.55),64,w,int(w*.675))
render('Heck',(-8.2,8.35,4.8),63,w,int(w*.675))
render('Seite',(12.4,-.14,2.46),64,w,int(w*.675))
for sign,name in [(-1,'WischerVorne'),(1,'WischerHinten')]:
    target=Vector((0,sign*.77,2.475))
    render(name,(sign*.29,sign*3.93,2.77),55,1100,664)
if not proof:
    target=Vector((0,1.515,1.48))
    render('Dreipunkt',(-1.35,6.6,5.48),62,w,int(w*.75))
    target=Vector((0,-.13,1.49))
    aim(cam,(8.5,-8.7,4.55))
    cam.data.lens=64
    scene.render.resolution_y=int(w*.675)
    scene.render.filepath='//Vorschau.png'
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(Path('Trac320.blend').resolve()))
    # The catalog represents the entire series. Hide the number and
    # its underline only in these two stills, after saving the editable scene.
    paint(1)  # Silberdistel for both the mod selector and the shop.
    for obj in scene.objects:
        if obj.name.startswith('Typ') or obj.name=='Motorhaube_red':
            obj.hide_render=True
    render('icon',(8.1,-8.8,4.8),66,512,512)
    floor.hide_render=True
    scene.render.film_transparent=True
    render('store',(8.1,-8.8,4.8),67,512,512)
