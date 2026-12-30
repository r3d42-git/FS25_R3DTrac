"""Seat-mounted mechanical controls. Dimensions below in millimetres, Y up."""
from math import cos, sin, tau

def build(g):
    from cockpit import glyphs

    def m(*v):
        return tuple(a/1000 for a in v)

    def box(mat, x, y, z, w, h, d, r=0, angle=0):
        g.box(mat, m(x,y,z), m(w,h,d), r/1000, angle)

    def turned(mat, x, z, profile, count=24):
        # Trace the outside from bottom to top. Flat annuli form the boot folds.
        last = None
        for y, radius in profile:
            ring = [m(x+radius*cos(tau*i/count), y, z+radius*sin(tau*i/count))
                    for i in range(count)]
            if last:
                for i in range(count):
                    g.face(mat, [last[i-1], ring[i-1], ring[i], last[i]])
            last = ring

    def label(text, x, y, z, size):
        for tri in glyphs(text):
            g.face('dialPrint', [m(x-u*size, y, z+v*size) for u,v in tri])

    g.part('Seitenpult', 285)
    # Steel carrier, moulded saddle, piping and the inset dark switch panel.
    box('black', -386, 2042, -165, 165, 53, 420, 18)
    box('binnacle', -425, 2085, -12, 340, 90, 370, 23)
    box('lip', -425, 2119, -12, 341, 5, 371, 2)
    box('binnacle', -425, 2127, -12, 340, 14, 370, 6)
    box('dial', -425, 2134, -12, 319, 5, 349, 2)
    box('black', -379, 2089, -322, 184, 70, 315, 21)
    box('seatHide', -379, 2130, -331, 190, 62, 322, 25)
    box('seatSeam', -379, 2133, -331, 191, 4, 323, 1.8)
    box('seatInset', -379, 2153, -331, 157, 24, 288, 10)
    for x in (-281, -569):
        for z in (-173, 149):
            turned('steel', x, z, [(2136,4),(2138,3),(2138,0)], 10)
            box('black', x, 2138, z, 4, .45, 1)

    x,z,r = -317,53,45
    turned('gaugeRing', x,z, [(2136,r),(2140,r),(2142,r-2),(2142,0)])
    folds = [(2141,r-4)]
    for i in range(4):
        h, a = 2143+i*8, r-5-i*6
        folds.extend([(h,a),(h+2,a),(h+6,a-8)])
    turned('rubber', x,z, folds+[(2175,11),(2175,0)])
    # Twin hydraulic quadrants with travel scales and colour-coded handles.
    for x,z,mat,n in [(-404,98,'ochre','I'), (-451,74,'red','II')]:
        box('gaugeRing', x,2138,83,41,5,131,2)
        box('black', x,2141,83,14,4,112,2)
        for j in range(11):
            box('ivory', x+13,2140.8,33+10*j, 8 if j%5==0 else 4, .8, 1.6)
        box('steel', x,2166,z,6,54,13,1)
        box('black', x,2192,z,32,20,27,6)
        box(mat, x,2201,z,30,9,25,4)
        label(n,x,2206,z,13)

    for i, name in enumerate(('F1','F2','P1','P2')):
        x = -344-i*31
        box('gaugeRing',x,2139,-50,28,6,47,2)
        box('black',x,2143,-50,25,7,44,2)
        box('rubber',x,2149,-50,21,13,38,3,.18)
        box('ochre' if i<2 else 'red',x,2157.6,-62,13,2,4,1,.18)
        label(name,x,2137,-15,13)
    for x,name in [(-376,'-'),(-409,'FM'),(-442,'+')]:
        turned('black',x,-128,[(2136,14),(2141,14),(2141,0)])
        turned('grey',x,-128,[(2140,11),(2151,11),(2153,9),(2153,0)])
        label(name,x,2153.5,-128,11)
    # Recessed storage pocket with a ribbed bottom.
    box('black',-526,2138,-15,95,5,313,2)
    for i in range(22):
        box('rubber',-526,2141,-154+i*13,78,3,4,1)
    for x in (-573,-479):
        box('binnacle',x,2144,-15,7,17,318,3)
    for z in (-171,141):
        box('binnacle',-526,2144,z,96,17,7,3)
    box('black',-286,2138,-110,16,5,99,2)
    for j in range(9):
        box('ivory',-305,2137,-148+j*10,12 if j%4==0 else 6,1,1.5)
    label('MIN',-306,2137,-158,9)
    label('MAX',-306,2137,-56,9)

    g.part('Handgas',285)
    box('steel',-286,2121,-81,6,113,12,1)
    box('black',-286,2174,-81,34,19,22,5)
    box('ochre',-286,2183,-81,36,12,24,4)
    for z in (-87,-81,-75):
        box('black',-286,2189,z,24,1,2)

    # Both lever groups get seat-local pivots after import.
    x,z,h = -316,70,2289
    g.part('Fahrhebel',285)
    g.rod('steel',m(x,2148,53),m(x,h-53,z),.008,16)
    turned('black',x,z,[(h-66,0),(h-66,14),(h-61,18),(h-47,18),
                        (h-27,24),(h-18,25),(h-7,22),(h-2,17),(h-2,0)])
    turned('ochre',x,z,
           [(h-9,23),(h-6,23),(h-4,20),(h-4,0)])
    turned('rubber',x,z,[(h-4,19),(h,16),(h,0)])
    label('F N R',x,h+.5,z,10)
