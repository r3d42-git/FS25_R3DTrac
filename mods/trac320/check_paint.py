"""Check the packed vehicle, named finishes and geometry across all shop configurations."""
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import json
import math
import os
import re
import sys
import check
import paint
import stacks
import sound


def validate(archive):
    with ZipFile(archive) as package:
        for name in package.namelist():
            if name.endswith(('.xml','.i3d')):
                content=package.read(name)
                if name==sound.XML:
                    # Prefab filenames contain the recorded model name.
                    content=re.sub(rb'file="sounds/FD_MbTrac[0-9_a-zA-Z]*[.]gls"',b'',content)
                assert not re.search(rb'mb[ _-]?trac',content,re.I),name
        store=ET.fromstring(package.read('modDesc.xml'))
        vehicle=ET.fromstring(package.read(check.VEHICLE))
        scene=ET.fromstring(package.read(check.SCENE))
    assert vehicle.findtext('storeData/name')==paint.NAME
    assert vehicle.findtext('storeData/brand')=='LIZARD'
    assert all(store.findtext('title/'+lang)==paint.NAME for lang in ('de','en'))
    for key,rgb,detail in [('thistle','0.649 0.642 0.506','metallicPaint'),
                           ('forest','0.0105 0.024 0.012','calibratedPaint'),
                           ('tracRed','0.3587 0.0328 0.0352','calibratedPaint'),
                           ('cream','0.87 0.752 0.535','calibratedPaint'),
                           ('municipal','1 0.2326 0','calibratedPaint'),
                           ('blue','0 0.1255 0.5192','calibratedPaint'),
                           ('lime','0.7339 0.8491 0.1304','calibratedPaint'),
                           ('pine','0.1134 0.1334 0.0607','calibratedPaint'),
                           ('jet','0.01 0.01 0.01','calibratedPaint'),
                           ('graphite','0.039 0.0454 0.051','calibratedPaint')]:
        material=scene.find(f"Materials/Material[@name='fw_{key}']")
        assert material.get('customShaderId')=='14'
        params={p.get('name'):p.get('value') for p in material.findall('CustomParameter')}
        assert params['colorScale']==rgb and params['clearCoatSmoothness']=='0.85'
        spec=material.find("Custommap[@name='detailSpecular']").get('fileId')
        assert scene.find(f"Files/File[@fileId='{spec}']").get('filename').endswith('/'+detail+'_specular.png')
    parts=scene.find('Scene')
    outlet=parts.find(".//*[@name='exhaustPartical']")
    assert all(math.isclose(a,b,abs_tol=1e-5) for a,b in
               zip(map(float,outlet.get('translation').split()),stacks.OUTLET,strict=True))
    assert outlet.get('rotation')=='60 0 0'
    for name in ('Triquetta','Ansaugung','Abgas','FluegelVL','FluegelVR'):
        assert parts.find(f"./*/TransformGroup/TransformGroup[@name='FW_{name}']") is not None, name
    presets=vehicle.findall('design4Configurations/design4Configuration')
    rims=vehicle.findall('rimColorConfigurations/rimColorConfiguration')
    materials={m.get('materialId'):m.get('name') for m in scene.find('Materials')}
    shapes={n.get('nodeId'):n for n in parts.iter('Shape')}
    expected=[]
    for opt,(key,de,en,rim,template) in zip(presets,paint.PRESETS,strict=True):
        assert opt.get('name')=='$l10n_'+key
        assert store.findtext(f"l10n/text[@name='{key}']/de")==de
        assert store.findtext(f"l10n/text[@name='{key}']/en")==en
        assert opt.get('price')=='0'
        assert opt.find('dependentConfiguration').attrib==dict(name='rimColor',index=str(rim))
        assert rims[rim-1].get('materialTemplateName')==template
        expected.append({e.get('node') for e in opt.findall('objectChange')})
    assert len(presets)==6 and len(rims)==7 and len(expected[0])>=23
    assert all(len(group)==len(expected[0]) for group in expected)
    assert len(set.union(*expected))==len(presets)*len(expected[0])
    assert presets[3].get('name')=='$l10n_fwCreamRed'
    assert presets[4].get('name')=='$l10n_fwMunicipal'
    assert presets[4].find('dependentConfiguration').get('index')=='5'
    assert rims[5].get('materialTemplateName')=='LIZARD_ECRU1'
    assert presets[5].get('name')=='$l10n_fwBlue'
    assert presets[5].find('dependentConfiguration').get('index')=='7'
    assert rims[6].get('materialTemplateName')=='SHARED_WHITE2'
    assert [o for o in presets if o.get('isDefault')=='true']==[presets[1]]
    assert [o for o in rims if o.get('isDefault')=='true']==[rims[3]]
    assert presets[1].get('name')=='$l10n_fwThistle'
    assert vehicle.find('wheels/rimMaterial').get('materialTemplateName')==rims[3].get('materialTemplateName')
    # Opening the shop must select both colours without explicit overrides.
    shop=check.feldwerk(os.environ['FW'],'vehicle',archive,check.VEHICLE,'--appearance','--nodes')
    defaults={k:shop['appearance']['groups'][k]['index'] for k in ('motor','design4','rimColor')}
    assert defaults==dict(motor=1,design4=2,rimColor=4),defaults
    # Compare every painted mesh, including the dry cab lining and all four badges.
    def surfaces(group):
        nodes=[shapes[str(shop['schema']['mappings'][label])] for label in group]
        return {(s.get('name').split('_paint')[0],s.get('shapeId')):materials[s.get('materialIds')]
                for s in nodes}
    base=surfaces(expected[1])
    assert len(base)==len(expected[1])
    recolour={'fw_thistle':'fw_cream','fw_thistle_dry':'fw_cream_dry',
              'fw_forest':'fw_tracRed','fw_black':'fw_black','fw_grey':'fw_grey'}
    assert surfaces(expected[3])=={key:recolour[colour] for key,colour in base.items()}
    municipal=surfaces(expected[4])
    assert municipal.keys()==base.keys()
    for (name,shape_id),colour in municipal.items():
        if name.startswith('Motorhaube_grey'):
            assert colour=='fw_grey'
        elif name.endswith('_letter'):
            assert colour=='fw_black'
        elif name.startswith(('Kabine','Tuer','Motorhaube')):
            assert colour==('fw_municipal_dry' if 'Innen' in name else 'fw_municipal')
        else:
            assert colour=='fw_jet',name
    blue=surfaces(expected[5])
    assert blue.keys()==base.keys()
    for (name,shape_id),colour in blue.items():
        if name.endswith('_letter'):
            assert colour=='fw_silver'
        elif name.startswith('Motorhaube_grey'):
            assert colour=='fw_black'
        elif name in ('Motorhaube_grille','Kabine_roofTrim','Tragrahmen_tank'):
            assert colour=='fw_jet'
        else:
            assert colour==('fw_blue_dry' if 'Innen' in name else 'fw_blue'),name
    for label in set.union(*expected):
        node=str(shop['schema']['mappings'][label])
        title=shapes[node].get('name')
        active=label in expected[1] and (not title.startswith('Typ') or title.startswith('Typ180_'))
        assert shop['appearance']['nodes'][node]['visible']==active,title
    results=[]
    deck = parts.find(".//TransformGroup[@name='FW_Trapez']")
    assert deck is not None and deck.get('visibility','true')=='true'
    for name in ('Trapez_grey','Trapez_steel'):
        assert deck.find(f"Shape[@name='{name}']").get('visibility','true')=='true'
    for wheel,motor,index in product(range(1,10),range(1,5),range(1,len(presets)+1)):
        rim=paint.PRESETS[index-1][3]
        # Feldwerk does not auto-apply dependentConfiguration. Verify that link in
        # the file above, then apply both indices explicitly in the scene check.
        j=check.feldwerk(os.environ['FW'],'vehicle',archive,check.VEHICLE,'--appearance','--nodes',
                         '--steps','10','--config',str(wheel),'--option',f'motor={motor}',
                         '--option',f'design4={index}',
                         '--option',f'rimColor={rim}')
        assert not j['schema']['mapping_issues'] and not j['physics']['unresolved_references']
        mapping=j['schema']['mappings']
        app=j['appearance']
        nodes=app['nodes']
        for k,v in dict(motor=motor,design4=index,rimColor=rim).items():
            assert app['groups'][k]['index']==v
        assert 'design9' not in app['groups'] and 'fwDeck' not in mapping
        assert nodes.get(deck.get('nodeId'),{}).get('visible',True)
        assert not {'moduleFrame','moduleJoint'}.intersection(mapping)
        number=('180','210','235','320')[motor-1]
        assert [code for code in ('180','210','235','320')
                if nodes[str(mapping['r3dTyp'+code])]['visible']]==[number]
        assert app['groups']['motor']['options'][motor-1]['name']=='R3D-trac'+number
        visible={}
        for label in set.union(*expected):
            node=str(mapping[label])
            shape=shapes[node]
            title=shape.get('name').split('_paint')[0]
            enabled=label in expected[index-1]
            if title.startswith('Typ'):
                enabled=enabled and title=='Typ'+number+'_letter'
            assert nodes[node]['visible']==enabled,(label,title,enabled)
            if enabled:
                assert title not in visible
                visible[title]=materials[shape.get('materialIds')]
        for title,colours in {
            'Typ'+number+'_letter':('black','black','silver','black','black','silver'),
            'Motorhaube_letter':('black','black','silver','black','black','silver'),
            'Motorhaube_cap':('lime','forest','jet','tracRed','municipal','blue'),
            'Motorhaube_grille':('lime','forest','jet','tracRed','municipal','jet'),
            'Kabine_roofTrim':('pine','thistle','graphite','cream','municipal','jet'),
            'Trapez_pine':('pine','forest','graphite','tracRed','jet','blue'),
            'Heckfluegel_lime':('lime','forest','jet','tracRed','jet','blue'),
            'FluegelVL_wing':('lime','forest','jet','tracRed','jet','blue'),
            'FluegelVR_wing':('lime','forest','jet','tracRed','jet','blue'),
            'Kabine_lime':('lime','thistle','jet','cream','municipal','blue'),
            'TuerR_lime':('lime','thistle','jet','cream','municipal','blue'),
            'TuerL_lime':('lime','thistle','jet','cream','municipal','blue'),
            'Motorhaube_lime':('lime','thistle','jet','cream','municipal','blue'),
        }.items():
            assert visible[title]=='fw_'+colours[index-1]
        for part in ('TuerL', 'TuerR', 'Kabine'):
            for key in ('lime','pine'):
                assert visible[part+'Innen_'+key] == visible[part+'_'+key]+'_dry'
        results.append([wheel,motor,index,rim])
    return dict(name=paint.NAME,brand='LIZARD',sha256=check.digest(archive),cases=len(results),shop=defaults,
                columns=['wheel','motor','design4','rimColorExplicit'],selections=results)


if __name__=='__main__':
    report=validate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(report,ensure_ascii=False)+'\n')
    print(report['cases'],'geprüfte Kombinationen')
