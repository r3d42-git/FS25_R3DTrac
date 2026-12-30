"""LS25 vehicle surfaces using the detail library and six LS22 maps."""
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree as ET


def install(model, ls22, folder):
    files=model.find('Files')
    materials=model.find('Materials')
    def file(i,path):
        ET.SubElement(files,'File',fileId=str(i),filename=path)
    for i,stem in ((4,'glow'),(10,'mirror'),(14,'vehicle')):
        file(i,'$data/shaders/'+stem+'Shader.xml')
    for i,stem in {3:'default_vmask',8:'default_normal',11:'white_diffuse',19:'detailLibrary/flat_normal',
                   54:'connectionHoses/hosesPipes_vmask',75:'detailLibrary/metallic/glass/glassHeadlight_specular',
                   85:'window_diffuse',91:'rasterPattern_diffuse'}.items():
        file(i,'$data/shared/'+stem+'.png')
    for ids,key in [((95,96,97),'assetLibraryDecals'),((None,48,49),'rearHitch'),
                    ((None,98,99),'lights/lizard/sideMarker05')]:
        for i,suffix in zip(ids,('diffuse','normal','vmask')):
            if i:
                file(i,f'$data/shared/assets/{key}_{suffix}.png')
    (folder/'textures').mkdir()
    for start,key in ((12,''),(52,'Engine'),(60,'Interior')):
        for j,suffix in enumerate(('normal','vmask')):
            stem=key+'_'+suffix
            dst='textures/r3dTracBody'+stem
            copyfile(ls22/f'fastrac4220{stem}.dds',folder/(dst+'.dds'))
            file(start+j,dst+'.png')

    details={
        'paint': (15,16,17,'calibrated/metallicPaint'),
        'enamel': (23,24,25,'calibrated/calibratedPaint'),
        'poly': (18,19,20,'nonMetallic/plastic/plasticPainted'),
        'rubber': (28,29,30,'nonMetallic/rubber/rubber'),
        'bright': (26,19,27,'metallic/clear'),
        'nickel': (31,19,32,'metallic/silverScratched'),
        'brass': (21,19,22,'metallic/scratched'),
        'cast': (26,80,81,'metallic/silverBumpy'),
        'liner': (62,63,64,'nonMetallic/fabric/fabric1'),
        'vinyl': (77,78,79,'nonMetallic/leather/perforatedSynthetic2'),
        'glass': (26,19,86,'calibrated/grainSmall'),
    }
    assigned={19}
    for d,n,s,stem in details.values():
        for i,kind in zip((d,n,s),('diffuse','normal','specular')):
            if i not in assigned:
                assigned.add(i)
                name=stem+'Black' if i==28 else stem
                file(i,f'$data/shared/detailLibrary/{name}_{kind}.png')
    def add(i,name,**kw):
        return ET.SubElement(materials,'Material',name=name,materialId=str(i),**kw)
    add(1,'collision',diffuseColor='.1 .1 .1 1')
    mirror=add(57,'mirror_mat',customShaderId='10',diffuseColor='0 0 0 1',specularColor='.5 .5 .5')
    ET.SubElement(mirror,'Reflectionmap',type='planar',refractiveIndex='10',bumpScale='0.1')
    def coat(i,maps,finish,tint=None):
        mat=add(i,'window_glassWindow_mat' if i==75 else f'r3d_{finish}_{i}',customShaderId='14')
        params={}
        if tint:
            params['colorScale']=tint
        if finish in ('paint','enamel'):
            params.update(clearCoatIntensity='.45',clearCoatSmoothness='.82',smoothnessScale='.90')
        if finish in ('liner','rubber'):
            params['porosity']='1' if finish=='liner' else '.5'
        for key,value in params.items():
            ET.SubElement(mat,'CustomParameter',name=key,value=value)
        for key,idx in zip(('detailDiffuse','detailNormal','detailSpecular'),details[finish]):
            ET.SubElement(mat,'Custommap',name=key,fileId=str(idx))
        for tag,idx in zip(('Texture','Normalmap','Glossmap'),maps):
            ET.SubElement(mat,tag,fileId=str(idx))

    dark='.012 .012 .012'
    frame='.026 .026 .029'
    for i,kind,tint in [(2,'nickel',None),(3,'paint',frame),(50,'brass','.94 .75 .31'),(51,'bright',None)]:
        coat(i,(11,12,13),kind,tint)
    for i,kind,tint in [(61,'rubber',None),(62,'paint',dark),(63,'nickel',None),(64,'poly',None)]:
        coat(i,(11,52,53),kind,tint)
    for i,kind,tint in [(24,'poly',dark),(43,'paint',dark),(44,'poly','0.08 0.08 0.08'),
                        (45,'poly','.33 .01 .01'),(46,'nickel',None),(48,'rubber',None),
                        (49,'cast','.74 .75 .76'),(54,'poly','.84 .36 .018'),(59,'poly',dark),
                        (80,'liner','.56 .50 .37'),(81,'poly','0.08 0.08 0.08'),
                        (82,'poly','.54 .54 .54'),(84,'vinyl','.05 .05 .05')]:
        coat(i,(11,60,61),kind,tint)
    coat(4,(95,96,97),'nickel')
    coat(22,(11,98,99),'poly',dark)
    coat(26,(11,48,49),'poly',frame)
    coat(27,(11,48,49),'nickel')
    coat(29,(11,8,54),'enamel',dark)
    coat(60,(91,8,3),'glass')
    coat(75,(85,8,3),'glass')
