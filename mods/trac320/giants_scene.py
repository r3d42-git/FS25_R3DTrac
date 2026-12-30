"""Rebuild the articulation tree from GIANTS' 4220 pivots in vehicle space.

The integer handles are a stable interface with our cab, lighting and linkage
builders. LS25 index paths are derived only after mounting all equipment.
"""
from xml.etree import ElementTree as ET
import equipment
import stacks

# LS22 node ranges -> first R3D handle, inclusive. No original exterior,
# controls, wheels guards, decals, loader console or digital dashboard.
RANGES = (
    (1,24,1),(82,87,143),(89,94,151),(96,97,166),(99,116,168),(117,117,186),
    (118,124,188),(125,196,195),(204,209,274),(211,216,280),(223,225,287),
    (227,235,323),(236,238,341),(246,253,354),(254,270,365),(271,273,383),
    (275,276,386),(277,279,389),(281,284,392),(285,285,396),(290,290,397),
    (292,293,399),(298,298,431),(303,304,438),(306,306,441),(307,307,443),
    (313,313,454),(316,316,446),(327,327,459),(340,342,481),(343,343,548),
    (344,344,550),(346,348,553),(349,352,557),(353,353,568),(358,359,565),
    (361,362,569),(363,363,578),(368,369,575),(371,373,579),(374,382,583))
SHAPES = {
    1:1,4:185,6:186,7:187,8:3,9:188,11:189,12:190,13:4,24:5,
    158:191,162:192,173:193,177:194,181:195,183:49,193:50,194:51,200:52,201:53,
    207:54, **{210+i*3:196+i for i in range(13)}, **{250+i*3:69+i for i in range(5)},
    281:211,282:212,284:213,324:254,325:255,327:256,345:214,346:215,347:88,
    348:89,350:216,351:90,352:91,355:217,358:218,**{366+i:219+i for i in range(12)},
    381:231,387:232,394:233,395:234,434:115,436:117,438:119,441:120,443:122,
    446:125,454:132,459:137,482:150,483:151,543:169,550:171,554:174,555:175,
    557:176,558:184,559:243,560:244,565:246,566:179,569:247,570:248,575:250,
    576:182,579:251,583:183}
RENAME = {1:'mainComponent',2:'r3dTrac_root',6:'steeringBarBackLeft',11:'steeringBarBackRight',
          7:'brakeRearLeft',12:'brakeRearRight',19:'outdoorCamera',20:'indoorCamera',
          167:'attacherJointBackArmMainRef',173:'attacherJointFrontArmBottomTrans',
          177:'bottomLinkFrontLeftParts1',181:'bottomLinkFrontRightParts1',
          157:'attacherJointBackArmBottomTrans',344:'attacherJointBackArmMainRefFrame',
          284:'cardanRear',289:'seatJoint',394:'mainArmHyd',395:'mainArmHydPunch',
          482:'interior_vis',483:'interior_lod1',550:'seatskinning',557:'axisComponent',
          559:'axisFrontLeft',569:'axisFrontRight'}
for i in range(366,370):
    RENAME[i]='stabiliser'+('Top' if i<368 else '')+'Back'+('Left' if i%2==0 else 'Right')


def vec(values):
    return ' '.join(f'{v:.7g}' if abs(v)>1e-6 else '0' for v in values)


def create(ls22, lights):
    source=ET.parse(ls22/'fastrac4220.i3d').find('Scene')
    old={int(o.get('nodeId')):o for o in source.iter() if o.get('nodeId')}
    parent={int(c.get('nodeId')):int(o.get('nodeId','0')) for o in source.iter() for c in o}
    root=ET.Element('i3D',name='R3D-trac',version='1.6')
    root.set('{http://www.w3.org/2001/XMLSchema-instance}noNamespaceSchemaLocation',
             'http://i3d.giants.ch/schema/i3d-1.6.xsd')
    for tag in ('Files','Materials','Shapes','Scene','UserAttributes'):
        ET.SubElement(root,tag)
    nodes={0:root.find('Scene')}
    def part(i,p,name,t='',r='',**attrs):
        tag='Shape' if i in SHAPES else 'TransformGroup'
        if i in SHAPES:
            attrs.update(shapeId=str(SHAPES[i]),collision='false',clipDistance='300',
                         castsShadows='true',receiveShadows='true')
        if i in (19,20,340):
            tag='Camera'
            attrs.update(fov='54.4322',nearClip='0.1',farClip='10000')
        if i in (1,557,554,555,543):
            attrs.pop('collision')
            attrs.update(nonRenderable='true',collisionFilterGroup='0x10004',collisionFilterMask='0xfe3ffb83')
            if i in (1,557):
                attrs.update(dynamic='true',compound='true')
            elif i==543:
                attrs.update(kinematic='true',compound='true',collisionFilterGroup='0x40000000',
                             collisionFilterMask='0x20000000')
            else:
                attrs.update(compoundChild='true',density='0.001',visibility='false')
        if i==24:
            attrs.update(nonRenderable='true',visibility='false')
        if i in (192,199,481):
            attrs['lodDistance']='0 50' if i==481 else '0 25'
        if i==550:
            attrs['skinBindNodeIds']='556 289'
        if t and any(map(float,t.split())):
            attrs['translation']=t
        if r and any(map(float,r.split())):
            attrs['rotation']=r
        assert i not in nodes,i
        nodes[i]=ET.Element(tag,name=name,nodeId=str(i),**attrs)
        owners[i]=p

    owners={}
    handles={a+i:k+i for a,b,k in RANGES for i in range(b-a+1)}
    # LS22 link caps carry separate decals. All fourteen markings are new.
    handles={j:i for j,i in handles.items() if not (138<=j<=177 and j%3==0)}
    handles.update({0:0,95:157,239:344,244:364,245:363,210:487})
    # Explicit pivots at the new cab, wheel centres, pedals and attachment points.
    pose={2:('', ''), 5:('.170968 -.004587 .002072',''),10:('-.151853 -.004587 .002072',''),
          6:('-.0872 -.0187 .2039','180 -89.14 180'),11:('.106 -.0186 .2039','0 90.29 0'),
          14:('0 .838 1.494',''),15:('.404 .784 -1.295',''),16:('-.390 .784 -1.292',''),
          146:('0 2.315 .075','49.501 180 0'),148:('-.183 -.016 .008','0 180 87.2'),
          174:('-.004 .031664 .799358',''),166:('0 .034152 -.996','1.964 0 0'),167:('0 .025 -.542','-75.352 0 180'),
          285:('-.008 2.202 .008',''),287:('.008 -2.202 .029',''),288:('0 1.932 -.334',''),
          327:('-.099556 1.732758 .569427',''),328:('-.07644 -.18776 -.31743','-28.37 5.54 1.85'),
          344:('0 1.294 -1.567','-121.285 0 0'),363:('-.275 .007 .424','148.7 6.525 -176.55'),
          364:('.275 .007 .424','-148.684 6.293 -2.977'),396:('.01 2.248 .412',''),
          438:('-.480205 2.7952 .526538','-121.839 24.5 75.689'),
          482:('',''),483:('',''),487:('',''),557:('0 .838 1.494',''),
          558:('.009 .948 -1.348',''),559:('.736 -.972 1.346',''),569:('-.754 -.972 1.346',''),
          568:('.20977 -.005 .002',''),578:('-.191853 -.005 .002','')}
    pose.update({k:('','') for k in (275,276,277,278,279)})
    parents={166:156,167:156,487:486,**{i:345 for i in (354,357,360,361,363,364)},
             383:382,389:388,441:440,443:440,446:440,454:451,459:451}
    for j,i in handles.items():
        if not i: continue
        node=old[j]
        p=parents[i] if i in parents else handles[parent[j]]
        def read(attr):
            values=list(map(float,node.get(attr,'0 0 0').split()))
            if parent[j]==2 and attr=='translation':
                values=[v+float(s) for v,s in zip(values,old[2].get(attr).split())]
            return vec(values)
        t,r=pose.get(i,(read('translation'),read('rotation')))
        part(i,p,RENAME.get(i,node.get('name')),equipment.POSITIONS.get(i,t),r)

    # Independently pivoted left and right arms. A single LS22 draw call
    # supplies both sides. The LS25 cylinder solver uses distinct endpoints.
    for side,lower,upper,sign in [('Right',158,350,-1),('Left',162,346,1)]:
        arm='attacherJointBackArm'
        part(lower,156,arm+'Bottom'+side,
             '-.273642 0 0' if sign<0 else '.285651 -.004038 -.004654',
             '179.435 -10.151 172.177' if sign<0 else '179.079 9.731 -172.51')
        part(lower+1,lower,arm+'Bottom'+side+'Ref','0 0 1.012' if sign<0 else '0 0 1.006')
        part(lower+2,lower,arm+'MainPart'+side+'Ref',
             '.0126 -.0208 .55493' if sign<0 else '-.0156 -.0192 .54986',
             '105.38 -5.622 -4.491' if sign<0 else '105.483 3.774 3.04')
        part(upper,345,arm+'MainPart'+side,f'{sign*.355955} 0 .421',
             '125.495 2.904 -175.211' if sign<0 else '125.512 -3.842 173.655')
        part(upper+1,upper,'boltsDecals6'+side)
        part(upper+2,upper,'exteriorDecals3'+side)
    part(345,344,'attacherJointBackArmMain')
    part(362,345,'attacherJointBackArmMainLocalRef','0 0 .421','125.61 0 -180')
    for i,side,s in [(382,'Left',-1),(388,'Right',1)]:
        part(i,i-1,'bottomArmHydraulic'+side+'LineStartRot',f'{s*.0015} -.061 0','-3.54 0 0')
        nodes[i+1].attrib.pop('translation',None)
        nodes[i+1].attrib.pop('rotation',None)
    part(140,2,'exitPoint','2.11 0 .092')
    part(141,2,'exitPointPassenger','2.11 0 1.27')
    part(142,2,'exhaustPartical',vec(stacks.OUTLET),'60 0 0')
    part(332,274,'passengerSeat01','.55 1.873 -.392')
    part(333,332,'passengerRoot')
    part(334,333,'passengerSeat01Skin','0 -.064 0')
    for i,name,t,r in [(335,'LeftHand','.116 .206 .36','-21 -90 0'),(336,'RightHand','-.15 .205 .394','-33 90 0'),
                        (337,'RightFoot','-.121 -.37 .619',''),(338,'LeftFoot','.084 -.37 .619','')]:
        part(i,333,'passengerSeat01Player'+name,t,r)
    part(339,332,'cameraPassenger','-.028 .869 -.076','158 0 180')
    part(340,339,'passengerSeatCamera1')
    part(419,396,'indicatorRot','0 -.005 -.25','50 0 0')
    part(420,419,'indicator')
    part(421,420,'indicatorStick')
    for i,side,t,r in [(432,'Left','.87988 -1.176484 2.558496','0 0 -30.76716'),
                       (435,'Right','-.703526 .71156 2.558496','0 0 -69.78967')]:
        part(i,431,'mirror'+side,equipment.POSITIONS[i],'-90 50 0')
        part(i+2 if i==432 else i+1,i,'decalMirror'+side+'Big',t,r)
    part(440,439,'interiorVisuals')
    part(451,439,'exteriorVisuals')
    part(485,2,'animations')
    part(486,485,'rearWindow')
    for i,side,s in [(499,'L',1),(509,'R',-1)]:
        part(i,485,'doorRot'+side,f'{s*.897} 1.681 -.369','-90 0 0')
        part(i+1,i,'door'+side)
    part(543,2,'exactFillRootNodeFuel','.799 .947 -.02')
    part(544,2,'cropSensor')
    part(545,544,'cropSensorTop',equipment.POSITIONS[545])
    part(546,544,'cropSensorLeft','1.285 2.782 .832')
    part(547,544,'cropSensorRight','-1.285 2.782 .832')
    part(556,1,'rootJoint','0 .878347 -.033912')
    for i in sorted(owners):
        nodes[owners[i]].append(nodes[i])
    lights(nodes[2])
    nodes[2][:]=sorted(nodes[2],key=lambda n:int(n.get('nodeId')))
    for i in (289,556):
        attrs=ET.SubElement(root.find('UserAttributes'),'UserAttribute',nodeId=str(i))
        ET.SubElement(attrs,'Attribute',name='liw',type='boolean',value='false')
    assert set(SHAPES)=={i for i,n in nodes.items() if n.tag=='Shape'}
    return ET.ElementTree(root)
