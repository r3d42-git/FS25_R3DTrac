"""Draw the R3D-trac nameplate as raised, forward-sloping metal type."""
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from paint import NAME
from engines import NUMBERS

# Squared shoulders, open counters and tapered strokes, in 100 cap-height units.
# Each glyph is drawn in reading order on both sides, including the numerals.
GLYPHS = {
'R': (104, [
 [(0,0),(0,100),(81,100),(93,97),(100,89),(101,81),(101,57),
  (98,47),(92,41),(79,38),(103,0),(69,0),(49,35),(30,35),(30,0)],
 [(30,57),(65,57),(70,59),(71,63),(71,72),(69,76),(65,77),(30,77)]]),
'3': (98, [
 [(0,28),(29,28),(32,22),(62,22),(67,24),(68,29),(68,36),(64,40),(29,40),
  (29,60),(62,60),(66,63),(66,74),(63,78),(32,78),(29,76),(28,72),(1,72),
  (2,84),(7,93),(16,98),(29,100),(72,100),(86,98),(94,91),(96,83),(96,64),
  (92,56),(82,51),(93,47),(97,39),(97,18),(93,9),(84,3),(72,0),(23,0),(10,3),(3,10)]]),
'D': (105, [
 [(0,0),(0,100),(69,100),(84,98),(96,90),(102,78),(103,66),(103,34),
  (102,22),(96,10),(84,2),(69,0)],
 [(30,24),(59,24),(67,26),(72,32),(73,40),(73,60),(72,68),(67,74),(59,76),(30,76)]]),
'-': (49, [[(2,34),(2,54),(47,54),(47,34)]]),
't': (64, [[(11,74),(11,93),(38,100),(38,74),(61,74),(61,54),
                        (38,54),(38,28),(41,22),(46,20),(61,20),(61,0),
                        (32,0),(21,3),(14,10),(11,20),(11,54),(0,54),(0,74)]]),
'r': (62, [[(0,0),(0,73),(26,73),(26,61),(32,68),(40,72),(50,74),(62,74),
 (62,50),(45,50),(35,48),(29,43),(27,35),(27,0)]]),
'a': (86, [
 [(3,55),(6,64),(15,71),(27,74),(62,74),(75,71),(82,64),(85,55),(85,0),
 (59,0),(59,8),(52,3),(43,0),(19,0),(8,3),(2,10),(0,20),(1,30),(6,38),
 (14,42),(26,44),(58,44),(58,49),(55,54),(50,56),(33,56),(28,55),(26,51),(3,51)],
 [(26,23),(29,18),(36,17),(50,17),(56,20),(58,24),(58,30),(33,30),(28,28)]]),
'c': (86, [
 [(85,29),(84,18),(80,9),(72,3),(60,0),(26,0),(13,3),(5,9),(1,18),(0,32),
  (0,44),(2,56),(6,65),(14,71),(26,74),(60,74),(73,71),(81,65),(85,55),
  (85,46),(59,46),(57,51),(51,54),(35,54),(29,51),(27,44),(27,30),(29,23),
  (35,20),(51,20),(57,23),(59,29)]]),
'1': (98, [[(5,75),(36,100),(69,100),(69,22),(93,22),(93,0),(6,0),
 (6,22),(39,22),(39,69),(19,55)]]),
'5': (98, [[(0,29),(29,29),(31,24),(36,22),(62,22),(68,26),(68,41),(63,45),
 (34,45),(28,40),(1,40),(4,100),(95,100),(95,78),(30,78),(29,63),(38,66),
 (72,66),(85,63),(94,55),(97,46),(97,20),(93,10),(84,3),(72,0),(25,0),(12,3),(4,11)]]),
'8': (98, [
 [(0,18),(0,39),(4,47),(14,52),(5,58),(2,66),(2,82),(6,91),(15,98),(27,100),
  (71,100),(83,98),(92,91),(96,82),(96,66),(93,58),(84,52),(94,47),(98,39),
  (98,18),(94,9),(85,3),(73,0),(25,0),(13,3),(4,9)],
 [(30,26),(35,21),(63,21),(68,26),(68,37),(63,41),(35,41),(30,37)],
 [(31,65),(36,61),(62,61),(67,65),(67,75),(62,79),(36,79),(31,75)]]),
'2': (98, [[(0,0),(0,22),(3,35),(11,43),(23,49),(61,60),(67,64),(67,74),
 (63,78),(34,78),(29,75),(28,67),(1,67),(1,79),(4,88),(11,95),(25,100),
 (72,100),(86,97),(94,90),(97,79),(97,62),(93,51),(86,45),(73,40),(36,29),
 (31,26),(30,22),(96,22),(96,0)]]),
'0': (103, [
 [(0,35),(0,65),(2,81),(8,92),(20,98),(34,100),(69,100),(83,98),(95,92),
  (101,81),(103,65),(103,35),(101,19),(95,8),(83,2),(69,0),(34,0),(20,2),(8,8),(2,19)],
 [(30,35),(32,27),(39,23),(64,23),(71,27),(73,35),(73,65),(71,73),(64,77),(39,77),(32,73),(30,65)]]),
}

def wordmark(g, side):
    def draw(contours, material, offset, scale, baseline=0):
        loops=[]
        for contour in contours:
            loop=[]
            for x,y in contour:
                v=y*scale+baseline
                u=offset+x*scale+.224*v
                loop.append(Vector((u*.00139,v*.00106,0)))
            loops.append(loop)
        flat=sum(loops,[])
        def world(p,depth):
            z = 1.493-side*(p.x-.653)*.86
            return (side*(.445+depth),1.707+p.y*.86-.016*(z-1.493),z)
        for tri in tessellate_polygon(loops):
            a,b,c=[flat[i] if isinstance(i,int) else i for i in tri]
            if (b-a).cross(c-a).z<0:
                b,c=c,b
            g.face(material,[world(t,.004) for t in (a,b,c)])
        for k,loop in enumerate(loops):
            area=sum(a.x*b.y-b.x*a.y for a,b in zip(loop,loop[1:]+loop[:1]))
            if (area<0)==(k==0):
                loop.reverse()
            for a,b in zip(loop,loop[1:]+loop[:1]):
                g.face('grey',[world(a,0),world(b,0),world(b,.004),world(a,.004)])
    cursor=0
    for i,letter in enumerate(NAME):
        size=1.0 if i<4 else .95
        if letter=='r':
            cursor-=3
        width,loops=GLYPHS[letter]
        draw(loops,'letter',cursor,size)
        cursor+=(width+7)*size

    # Fixed-width figure slots maintain the centre of the red underline.
    start=cursor+28
    slots=(98,98,103)
    original=g.current
    for number in NUMBERS:
        g.part('Typ'+number)
        cursor=start
        for digit,advance in zip(number,slots,strict=True):
            width,loops=GLYPHS[digit]
            draw(loops,'letter',cursor+.35*(advance-width),.70)
            cursor+=(advance+7)*.70
    g.current=original
    draw([[(0,0),(7,9),(223,9),(216,0)]],'red',cursor-220,1,-17)
    draw([[(0,0),(7,9),(20,9),(13,0)]],'red',cursor-243,1,-17)


def rear_badge(g):
    """Raised ivory R3D-trac wordmark viewed from the rear (-Z)."""
    text=NAME
    g.part('Heckschrift')
    g.box('black',(0,2.918,-.870),(.916,.129,.048),.011)
    width=sum(GLYPHS[ch][0]+8 for ch in text)-8+22
    cursor=-width/2
    for ch in text:
        advance,contours=GLYPHS[ch]
        loops=[[Vector(((cursor+x+.22*y)*.00110,(y-50)*.00077,0))
                for x,y in contour] for contour in contours]
        def place(pt,d):
            return -pt.x,2.910+pt.y,-.893-d
        flat=sum(loops,[])
        for tri in tessellate_polygon(loops):
            a,b,c=[flat[i] if isinstance(i,int) else i for i in tri]
            if (b-a).cross(c-a).z<0:
                b,c=c,b
            g.face('white',[place(t,.004) for t in (a,b,c)])
        for k,loop in enumerate(loops):
            if (sum(a.x*b.y-b.x*a.y for a,b in zip(loop,loop[1:]+loop[:1]))<0)==(k==0):
                loop.reverse()
            for a,b in zip(loop,loop[1:]+loop[:1]):
                g.face('silver',[place(a,0),place(b,0),place(b,.004),place(a,.004)])
        cursor+=advance+8
