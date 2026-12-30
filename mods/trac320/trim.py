from pathlib import Path
import json

def steps(g):
    from cockpit import glyphs
    g.part('Einstieg')
    for tri in json.loads(Path('steps.json').read_text()):
        g.face('steel',tri)
    for side in (-1,1):
        def tread(x,y,z):
            return (side*(.775-.075*z+x),1.4823+y,z)
        for j in range(13):
            for x in (-.013,.013):
                z=-.101+j*.019
                g.rod('silver',tread(x,-.001,z),tread(x,.0015,z),.005,12)
        for tri in glyphs('R3D'):
            g.face('silver',[tread(side*v*.033,.0012,.196+side*u*.033) for u,v in tri])


def pedals(g):
    """Build matching pads on the original 118 x 85 mm footprints."""
    from cockpit import glyphs
    from hood import _rect, _join
    c=.63
    s=(1-c*c)**.5
    for name,parent,x0,z0 in [('Fussplatte',2,.150422,.501075),
                              ('Bremspedal',327,-.150422,.437325)]:
        g.part(name,parent)
        # Local right, up the plate and out towards the driver's boot.
        def point(u,v,d):
            return (x0-u*.001,1.624185+(v*c+d*s)*.001,z0+(v*s-d*c)*.001)

        def plate(mat,profile):
            previous=None
            for w,h,r,d in profile:
                ring=[point(u,v,d) for u,v in _rect(-w,w,-h,h,r)]
                if previous is None:
                    g.face(mat,ring[::-1])
                else:
                    _join(g,mat,previous,ring)
                previous=ring
            g.face(mat,previous)

        plate('steel',[(56,39.5,11,-12),(59,42.5,14,-9),(59,42.5,14,-5)])
        plate('silver',[(59,42.5,14,-5),(57,40.5,12,-3)])
        plate('rubber',[(54,37.5,10,-3),(53,36.5,9,-.6)])
        for u in range(-44,45,11):
            for v in range(-28,29,14):
                if v==0 and abs(u)<22:
                    continue
                g.rod('steel',point(u,v,-.6),point(u,v,1.8),.0031,8)
        for tri in glyphs('R3D'):
            g.face('silver',[point(u*15,v*15,0) for u,v in tri])
