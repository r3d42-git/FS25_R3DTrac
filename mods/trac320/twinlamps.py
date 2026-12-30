"""Twin halogen pods in the front mudguard recesses, in metres."""
from math import cos, sin, tau


def build(g, side, optic):
    def p(x, y, z):
        return side*x, 2.108+y, z

    def ring(left, right, h, r, z, seam=None):
        # The two bezel halves meet on a straight vertical web.
        points = []
        for i, (x, v) in enumerate(((right,1),(left,1),(left,-1),(right,-1))):
            radius = 0 if x == seam else r
            u = 1 if x == right else -1
            for j in range(5):
                a = (i+j/4)*tau/4
                points.append(p(x+radius*(cos(a)-u), v*h+radius*(sin(a)-v), z))
        return points

    def face(mat, vertices):
        g.face(mat, vertices if side > 0 else vertices[::-1])

    def join(a, b, mat):
        for i in range(len(a)):
            face(mat, [a[i-1],a[i],b[i],b[i-1]])

    g.part('Doppelscheinwerfer')
    # Drawn shell, gasket groove and rolled lip. Leave the entire front open.
    back = ring(.935,1.151,.062,.025,.800)
    face('black', back[::-1])
    for inset,h,r,z in [(.005,.072,.022,.813), (0,.076,.019,.880),
                        (.002,.074,.017,.883), (0,.076,.019,.886),
                        (0,.076,.019,.903), (.004,.072,.015,.908)]:
        edge = ring(.920+inset,1.165-inset,h,r,z)
        join(back,edge,'black')
        back = edge

    seam = 1.056
    for left,right,x,w,beam in [(.924,seam,.997,.055,'litTop'),
                                (seam,1.161,1.106,.046,'litAux')]:
        g.part('Doppelscheinwerfer')
        front = ring(left,right,.072,.015,.908,seam)
        lip = ring(x-w-.003,x+w+.003,.067,.015,.908)
        join(front,lip,'black')
        g.part('Leuchten')
        seal = ring(x-w-.001,x+w+.001,.065,.013,.906)
        join(lip,seal,'rubber')
        join(seal,ring(x-w,x+w,.064,.012,.904),'opticChrome')
        # Each chamber has its own parabolic mirror, bulb and fluted cover.
        optic(g,side*x,2.108,.904,2*w,.128,beam=beam)

    # Slotted fasteners on the broad inboard flange.
    for y in (-.049,.049):
        g.rod('rubber',p(.931,y,.907),p(.931,y,.9082),.006,16)
        g.rod('steel',p(.931,y,.9082),p(.931,y,.9085),.0045,12)
        g.box('black',p(.931,y,.9086),(.006,.001,.0003))

    # Folded carrier fixed to the rear wall, with two aiming pivots.
    g.box('black',p(1.034,-.025,.755),(.182,.063,.012),.003)
    for x in (.968,1.100):
        g.box('black',p(x,-.022,.782),(.015,.048,.052),.003)
        g.rod('rubber',p(x,-.022,.795),p(x,-.022,.809),.019,16)
        g.rod('steel',p(x-.012,-.022,.780),p(x+.012,-.022,.780),.010,6)
        g.rod('steel',p(x-.020,-.025,.759),p(x-.020,-.025,.766),.007,6)
