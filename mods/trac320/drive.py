"""Install drive controls on the private tractor type only."""
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

SCRIPT = 'R3DDrive.lua'
KEYS = (
    ('R3D_FRONT_LOCK',7,'Vorderachssperre','Front differential lock'),
    ('R3D_REAR_LOCK',8,'Hinterachssperre','Rear differential lock'),
    ('R3D_4WD',9,'Allradantrieb','Four-wheel drive'),
)

def register(desc):
    ET.SubElement(desc.find('specializations'),'specialization',name='r3dDrive',
                  className='R3DDrive',filename=SCRIPT)
    ET.SubElement(desc.find('vehicleTypes/type'),'specialization',name='r3dDrive')
    actions=ET.SubElement(desc,'actions')
    bindings=ET.SubElement(desc,'inputBinding')
    def label(key,de,en):
        elem=ET.SubElement(desc.find('l10n'),'text',name=key)
        ET.SubElement(elem,'en').text=en
        ET.SubElement(elem,'de').text=de
    for action,key,de,en in KEYS:
        ET.SubElement(actions,'action',name=action,category='VEHICLE')
        entry=ET.SubElement(bindings,'actionBinding',action=action)
        ET.SubElement(entry,'binding',device='KB_MOUSE_DEFAULT',input=f'KEY_rctrl KEY_KP_{key}',
                      axisComponent='+',inputComponent='+',index='1')
        label('input_'+action,'R3D-trac – '+de,'R3D-trac – '+en)
        if action=='R3D_4WD':
            label(action+'_AUTO','Allradautomatik aktivieren','Enable automatic 4WD')
            label(action+'_ON','Dauerallrad einschalten','Engage permanent 4WD')
        else:
            label(action+'_ON',de+' einschalten','Engage '+en.lower())
        label(action+'_OFF',de+' ausschalten','Disengage '+en.lower())
    label('r3dSlowDown','Zum Sperren auf höchstens 15 km/h abbremsen',
          'Slow down to 15 km/h or less to lock the differentials')
    label('r3dUnlockFront','Vor dem Moduswechsel die Vorderachssperre lösen',
          'Release the front differential lock before changing drive mode')
    label('r3dDriveLoad','Last','Load')
    label('r3dDriveSlip','Schlupf','Slip')

def install(folder):
    shutil.copyfile(Path(__file__).with_name(SCRIPT),folder/SCRIPT)
    hud_atlas().save(folder/HUD, pixel_format="DXT5")

HUD = 'r3dDriveHud.dds'

def hud_atlas():
    """Render the 306 × 160 instrument at high resolution, then pack 4 × 4 states.

    Front lock implies AWD. Three otherwise impossible tiles distinguish
    hill control from manual locks. Cell 14 contains the two solid bar colours.
    """
    from math import cos, sin, radians
    from PIL import Image, ImageDraw, ImageFont
    sheet = Image.new('RGBA', (2048, 1024))
    scale = 4
    font = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
    fonts = {n: ImageFont.truetype(font, n*scale) for n in (10, 11, 12)}
    steel, ink, axis = '#202629', '#edf0ed', '#afb9bb'
    green, amber = '#afd44b', '#ffca64'
    hills = {4:1, 6:2, 12:3}

    def xy(x, y):
        return round(x*scale), round(y*scale)

    def arc(x, y, radius, start, end):
        steps = max(8, round(abs(end-start)*radius/60))
        angles = (radians(start+(end-start)*i/steps) for i in range(steps+1))
        return [xy(x+radius*cos(a), y+radius*sin(a)) for a in angles]

    # The meter centre lies beyond the right edge. Both fillets join its
    # 142-unit clearance arc tangentially. Keep the instruments legible over
    # the half-transparent face without a heavy outline or solid badges.
    outline = (arc(17.25,17,15,180,270) + arc(289.3,17,15,-90,48.17)
               + arc(394,134,142,228.17,174.59) + arc(243.67,148.25,9,-5.41,90)
               + arc(17.25,142.25,15,90,180))
    base = Image.new('RGBA', (306*scale,160*scale))
    face = ImageDraw.Draw(base)
    face.polygon(outline, fill=(21,27,30,128))
    face.line(arc(394,134,147.25,226.6,174.85), fill=(137,175,25,180),width=round(1.5*scale))
    face.line([xy(17,44.5),xy(270,44.5)],fill=(144,154,158,120),width=scale)
    face.line([xy(86,56),xy(86,144.5)],fill=(144,154,158,120),width=scale)
    for y in (84,130.5):
        face.rounded_rectangle((xy(100,y),xy(237,y+4)),radius=2*scale,fill=(147,160,163,145))

    for cell in range(16):
        column = cell%4
        locks = hills.get(cell, cell//4)
        awd = column%2 or cell in hills
        auto = column>=2 or cell in hills
        tile = base.copy() if cell!=14 else Image.new('RGBA',base.size)
        pen = ImageDraw.Draw(tile)

        def rect(x,y,r,b,colour,curve=0):
            pen.rounded_rectangle((xy(x,y),xy(r,b)),radius=round(curve*scale),fill=colour)

        def line(points,colour,width=1):
            pen.line([xy(x,y) for x,y in points],fill=colour,width=round(width*scale),joint='curve')

        def text(x,y,value,size,colour=ink):
            pen.text(xy(x,y),value,font=fonts[size],fill=colour,anchor='mm')

        if cell==14:
            rect(6,6,130,60,'#93b816')
            rect(160,6,285,60,'#25adc3')
        else:
            # Colour follows actual drive, independently of AUTO and locks.
            front = green if awd else axis
            rear = green if awd else ink
            text(29,23,'4×4' if awd else '4×2',12,rear)
            text(75,23,'AUTO' if auto else 'MAN',11,(green if awd else amber) if auto else ink)
            if locks:
                text(125,23,'15',12,amber)
                text(149,23,'km/h',10,amber)
            peak = [(197,28),(203,17),(208,24),(211,20),(216,28),(197,28)]
            line(peak,amber if cell in hills else axis,1.7)

            # The driveshaft leaves a gap at the shackle of an open lock.
            line([(44,87),(44,100)],front,2.4)
            line([(44,100),(44,110)],rear,2.4)
            for i,y in enumerate((77,123.5)):
                locked = locks & (1<<i)
                driven = awd or i==1
                colour = front if i==0 else rear
                line([(21,y),(67,y)],colour,2.4)
                for x in (21,67):
                    rect(x-5,y-11,x+5,y+11,colour,2)
                    if not driven:
                        rect(x-3,y-9,x+3,y+9,steel,1)
                    else:
                        for off in (-8,-3.5,1,5.5):
                            line([(x-4,y+off),(x,y+off+2),(x+4,y+off)],steel,1.5)
                mid = 44 if locked else 45
                sy = y-5 if locked else y-7
                shackle = arc(mid,sy,4.75,180,360)
                if locked:
                    shackle.append(xy(mid+4.75,y))
                pen.line([xy(mid-4.75,y)]+shackle,fill=amber if locked else ink,width=2*scale)
                rect(35,y-3,53,y+10,amber if locked else ink,3)
                if locked:
                    rect(42,y+1,46,y+5,steel,2)
                    rect(43,y+3,45,y+6,steel,1)
                else:
                    rect(37,y-1,51,y+8,steel,1)
        sheet.paste(tile.resize((512,256),Image.Resampling.LANCZOS),(512*column,256*(cell//4)))
    return sheet
