"""Prismatic diffusion of a single halogen source in each upper headlamp."""
from math import cos, exp, hypot, sin, tau
from xml.etree import ElementTree as ET

FLUTES = 16
MAP = 'textures/r3dHalogen'
UV = {
    'litTop': lambda x,y,z: (.5+(abs(x)-.997)/.110, .5+(y-2.108)/.128),
    'litAux': lambda x,y,z: (.5+(abs(x)-1.106)/.092, .5+(y-2.108)/.128),
}


def intensity(u,v):
    # Retrace a vertical prism to the reflector. Its narrow caustic changes
    # position with the curvature of the bowl towards the top and bottom.
    t = tau*FLUTES*(.5+.5*u)
    x = u+.045*sin(t)
    r = hypot(x,.96*v)
    edge = max(abs(u),abs(v))
    glint = (.5+.5*cos(t+1.9*u*(1-v*v)))**5
    groove = (.5+.5*cos(t))**8
    bowl = .22+.41*exp(-1.65*r*r)+.21*exp(-150*(r-.76)**2)
    filament = .8*exp(-17*r*r)+.34*exp(-6*x*x-130*v*v)
    level = (bowl+.28*glint-.22*groove+filament)*min(1, .34+6*(1-edge))
    return max(.06,min(1,level))


def install(model,folder):
    from PIL import Image
    from weather import write_bc1
    image=Image.new('RGB',(256,256))
    for j in range(256):
        for i in range(256):
            f=intensity((i-127.5)/128,(j-127.5)/128)
            image.putpixel((i,j), (round(255*f),round(255*f**1.06),round(255*f**1.22)))
    write_bc1(image,folder/(MAP+'.dds'))
    files=model.find('Files')
    fid=str(max(int(el.get('fileId')) for el in files)+1)
    ET.SubElement(files,'File',fileId=fid,filename=MAP+'.png')
    for key in UV:
        mat=model.find(f"Materials/Material[@name='fw_{key}']")
        mat.set('diffuseColor','.06 .06 .06 1')
        ET.SubElement(mat,'Texture',fileId=fid)
        ET.SubElement(mat,'Emissivemap',fileId=fid)
