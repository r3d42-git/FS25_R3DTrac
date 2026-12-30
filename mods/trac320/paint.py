"""Lizard R3D-trac paint presets, with shared mesh resources and matched rims."""
import copy
from xml.etree import ElementTree as ET

NAME='R3D-trac'
PACKAGE='FS25_R3DTrac'
PRESETS=[
    ('fwGreen','Hellgrün / Dunkelgrün','Light green / dark green',1,'MERCEDES_TRAC_GREEN_LIGHT'),
    ('fwThistle','Silberdistel','Silver thistle',4,'MERCEDES_TRAC_SILBERDISTEL_BRIGHT'),
    ('fwJet','Schwarz','Black',5,'SHARED_BLACKJET'),
    ('fwCreamRed','Creme / Rot','Cream / red',6,'LIZARD_ECRU1'),
    ('fwMunicipal','Kommunal – Orange / Schwarz','Municipal – orange / black',5,'SHARED_BLACKJET'),
    ('fwBlue','Blau / Weiß','Blue / white',7,'SHARED_WHITE2'),
]
# Use the game's SHARED_RED1 for the trim and Lizard's ecru for the rims.
EXTRA=dict(thistle=(.649,.642,.506), forest=(.0105,.024,.012),
           tracRed=(.3587,.0328,.0352), cream=(.87,.752,.535),
           municipal=(1,.2326,0),  # LS25 MERCEDES_UNIMOG_ORANGE
           blue=(0,.1255,.5192),  # LS25 NEWHOLLAND_BLUE1
           jet=(.01,.01,.01), graphite=(.039,.0454,.051))
RIM_KEYS=['lime','rimThistle','jet','rimEcru','jet','rimWhite']

def finishes(part, material):
    if part=='GPS':
        return None
    if material=='letter':
        return 'black','black','silver','black','black','silver'
    if part=='Motorhaube' and material.split('_')[0]=='grey':
        # Both chunks of the perforated grille and the narrow side vents.
        return ('grey',)*5+('black',)
    if material not in ('lime','pine','cap','wing','edge','tank','grille','roofTrim'):
        return None
    cab=part.removesuffix('Innen') in ('Kabine','TuerL','TuerR')
    bright=cab or (part=='Motorhaube' and material=='lime')
    default=dict(cap='lime',grille='lime',roofTrim='pine',wing='lime',edge='pine',tank='black').get(material,material)
    return (default, 'thistle' if bright else 'forest',
            'graphite' if default=='pine' else 'jet', 'cream' if bright else 'tracRed',
            'municipal' if cab or part=='Motorhaube' else 'jet',
            'jet' if material in ('grille','roofTrim','tank') else 'blue')

def set_shop_default(root):
    # Keep option indices stable for configured vehicles.
    paints=root.find('design4Configurations')
    rims=root.find('rimColorConfigurations')
    finish=paints.find("design4Configuration[@name='$l10n_fwThistle']")
    rim=rims[int(finish.find("dependentConfiguration[@name='rimColor']").get('index'))-1]
    for group,selected in ((paints,finish),(rims,rim)):
        for option in group:
            option.attrib.pop('isDefault',None)
        selected.set('isDefault','true')
    root.find('wheels/rimMaterial').set('materialTemplateName',rim.get('materialTemplateName'))

def add_options(root, path):
    rims=root.find('rimColorConfigurations')
    # Preserve the saved rim option indices, with an unbranded yellow in slot 2.
    rims[0].set('materialTemplateName','SHARED_YELLOW2')
    for i,(_,_,_,index,template) in enumerate(PRESETS):
        if i==0:
            rims.insert(0,ET.Element('rimColorConfiguration',materialTemplateName=template))
        elif index==len(rims)+1:
            ET.SubElement(rims,'rimColorConfiguration',materialTemplateName=template)
        assert rims[index-1].get('materialTemplateName')==template
    options=ET.Element('design4Configurations',title='$l10n_fwPaint')
    root.insert(list(root).index(rims),options)
    tree=ET.parse(path)
    materials=tree.find('Materials')
    ids={m.get('name'):m.get('materialId') for m in materials}
    max_id=max(map(int,ids.values()))
    for i,(name,values) in enumerate(EXTRA.items(),1):
        ids['fw_'+name]=str(max_id+i)
        ET.SubElement(materials,'Material',name='fw_'+name,materialId=str(max_id+i),
                      diffuseColor=' '.join(map(str,(*values,1))))
    # Match the metallic light finish and the gloss of the dark bodywork.
    for key,params in [('thistle','0.3861 1 0.86'),('forest','0.3362 1 0')]:
        materials.find(f"Material[@name='fw_{key}']").set('specularColor',params)
    scene=tree.find('Scene')
    node_id=max(int(n.get('nodeId','0')) for n in scene.iter())
    mappings=root.find('i3dMappings')
    choices=[]
    for key,_,_,index,_ in PRESETS:
        opt=ET.SubElement(options,'design4Configuration',name='$l10n_'+key,price='0')
        ET.SubElement(opt,'dependentConfiguration',name='rimColor',index=str(index))
        choices.append(opt)
    set_shop_default(root)
    # Append siblings under the original hinges. Each finish references the
    # same binary mesh. Glass, lights, rubber and mechanical parts are shared.
    def visit(group,indices):
        nonlocal node_id
        for n,shape in enumerate(list(group)):
            if not group.get('name','').startswith('FW_') or shape.tag!='Shape':
                visit(shape,indices+[n])
                continue
            part,_,key=shape.get('name').partition('_')
            cols=finishes(part,key)
            if not cols:
                continue
            assert len(cols)==len(choices)
            for i,colour in enumerate(cols):
                if i==0:
                    obj=shape
                    offset=n
                else:
                    node_id+=1
                    obj=copy.deepcopy(shape)
                    obj.set('nodeId',str(node_id))
                    obj.set('name',shape.get('name')+'_paint'+str(i+1))
                    obj.set('visibility','false')
                    offset=len(group)
                    group.append(obj)
                obj.set('materialIds',ids['fw_'+colour])
                label='fwLack'+obj.get('nodeId')
                ET.SubElement(mappings,'i3dMapping',id=label,node='0>'+'|'.join(map(str,indices+[offset])))
                ET.SubElement(choices[i],'objectChange',node=label,visibilityActive='true',visibilityInactive='false')
    visit(scene[0],[])
    ET.indent(tree)
    tree.write(path,encoding='utf-8',xml_declaration=True)
