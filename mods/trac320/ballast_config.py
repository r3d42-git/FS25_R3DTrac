"""Native LS25 ballast and front trailer joints. No runtime override of vehicle mass."""
from copy import deepcopy
from xml.etree import ElementTree as ET

STEPS=(500,1000,1500)
FRONT_Z=2.666
FRONT_STEP=.156
DECK_Y=1.887
REAR_STEP=.065
# Inner edge follows the deck cut-out, leaving a margin for its metal lip.
PLAN=[(-.552,-.962),(.552,-.962),(.612,-1.022),(.612,-1.957),
      (.563,-2.006),(.393,-2.006),(.36,-1.979),(.204,-1.533),
      (.164,-1.488),(-.164,-1.488),(-.204,-1.533),(-.36,-1.979),
      (-.393,-2.006),(-.563,-2.006),(-.612,-1.957),(-.612,-1.022)]
PROFILE=[(-.465,.567),(.465,.567),(.598,.694),(.598,.929),(.545,.982),
         (-.545,.982),(-.598,.929),(-.598,.694)]

TEXTS=[('r3dFront','Frontausstattung','Front equipment'),
       ('r3dRear','Heckgewicht','Rear ballast'),
       ('r3dLinkage','3-Punkt','Three-point linkage'),
       ('r3dNone','Ohne','None'),
       *((f'r3dKg{kg}',f'{kg:,} kg'.replace(',','.'),f'{kg:,} kg') for kg in STEPS)]

def centroid(profile):
    # Second coordinate of the centroid of the unchamfered casting section.
    pairs=list(zip(profile,profile[1:]+profile[:1]))
    area=[x*v-y*u for (x,y),(u,v) in pairs]
    return sum(a*(p[1]+q[1]) for a,(p,q) in zip(area,pairs))/(3*sum(area))

def fit(root,model):
    chassis=model.find('Scene')[0][0]
    mappings=root.find('i3dMappings')
    last=max(int(o.get('nodeId',0)) for o in model.find('Scene').iter())
    def reference(name,node):
        ET.SubElement(mappings,'i3dMapping',id=name,node=f'0>0|{list(chassis).index(node)}')
    def point(name,y,z,**attrs):
        nonlocal last
        last+=1
        node=ET.SubElement(chassis,'TransformGroup',name=name,nodeId=str(last),
                           translation=f'0 {y:.6f} {z:.6f}',**attrs)
        reference(name,node)

    for kg in STEPS:
        layers=kg//500
        point(f'r3dMassV{kg}',centroid(PROFILE),FRONT_Z+layers*FRONT_STEP/2)
        point(f'r3dMassH{kg}',DECK_Y+layers*REAR_STEP/2,centroid(PLAN))
        # Pin axis halfway between the lower and upper lugs of this stack.
        point(f'r3dTow{kg}',.793,FRONT_Z+layers*FRONT_STEP+.094,rotation='0 -90 0')
        for side in 'VH':
            ref=f'Ballast{side}{kg}'
            group=chassis.find(f"TransformGroup[@name='FW_{ref}']")
            group.set('visibility','false')
            reference('r3d'+ref,group)

    joints=root.find('attacherJoints')
    rear,front,high,low,tow=joints.findall('attacherJoint')
    assert [j.get('node') for j in (rear,front,high,low,tow)]==[
        'attacherJointBack','attacherJointFront','trailerAttacherJointBack',
        'trailerAttacherJointBackLow','trailerAttacherJointFront']
    # Preserve the three rear slots (1, 3, 4) and all five original indices
    # on the default machine. The selected block replaces slot 2 and drops 5.
    for joint in (front,high,low,tow):
        joints.remove(joint)
    fronts=ET.SubElement(joints,'attacherJointConfigurations',title='$l10n_r3dFront')
    backs=ET.Element('design10Configurations',title='$l10n_r3dRear')
    root.insert(list(root).index(root.find('design4Configurations')),backs)
    for side,group,tag,base in [('V',fronts,'attacherJointConfiguration','r3dLinkage'),
                               ('H',backs,'design10Configuration','r3dNone')]:
        for kg in (0,*STEPS):
            name=f'r3dKg{kg}' if kg else base
            opt=ET.SubElement(group,tag,name='$l10n_'+name,price=str(kg*2))
            if kg:
                ET.SubElement(opt,'component',node='mainComponent',additionalMass=str(kg),
                              additionalMassNode=f'r3dMass{side}{kg}',useTotalMassReference='false')
                ET.SubElement(opt,'objectChange',node=f'r3dBallast{side}{kg}',
                              visibilityActive='true',visibilityInactive='false')
            else:
                opt.set('isDefault','true')
            if side=='H':
                continue
            if kg:
                hook=deepcopy(tow)
                hook.set('node',f'r3dTow{kg}')
                hook.set('useTopLights','false')
                for change in hook.findall('objectChange'):
                    hook.remove(change)
                opt.extend([hook,deepcopy(high),deepcopy(low)])
            else:
                opt.extend([front,high,low,tow])
                for name in ('attacherJointFrontArmBottom','attacherJointFrontArmTop','bottomArmFrontHydraulic'):
                    ET.SubElement(opt,'objectChange',node=name,visibilityActive='true',visibilityInactive='false')

    # Match the sockets by their joint transform so they never address a
    # missing fifth joint. The ballast has no implement PTO through its body.
    names='attacherJointFront trailerAttacherJointFront'
    for port in [*root.findall('powerTakeOffs/output'),*root.findall('connectionHoses/target')]:
        if port.get('attacherJointIndices')=='2 5':
            del port.attrib['attacherJointIndices']
            port.set('attacherJointNodes',names if port.tag=='output' else
                     names+' '+' '.join(f'r3dTow{kg}' for kg in STEPS))
