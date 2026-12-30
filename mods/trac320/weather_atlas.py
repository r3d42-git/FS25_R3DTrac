"""Bake the R3D body mask and tangent frames using Blender's NumPy runtime."""
import json
from pathlib import Path
import struct
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from weather import WIDTH, HEIGHT
from wipers import FRONT, BACK

SIDE = 256
BORDER = 9
# Project on the two strongest in-plane axes, as in vehicleShader.
AXES = np.array([[2,1],[2,0],[0,1]])


def read(key, zone):
    path=Path(f'weather-{key}.bin')
    raw=path.read_bytes()
    count,slots,n,flags,packed=struct.unpack_from('<5I',raw,16)
    assert slots==1 and flags==3 and not packed and n<65536 and raw[56:60]==bytes(4)
    start=60+((2*count+3)//4)*4
    assert len(raw)==start+32*n+4 and raw[-4:]==bytes(4)
    xyz=np.frombuffer(raw,'<f4',3*n,start).reshape(-1,3)
    normal=np.frombuffer(raw,'<f4',3*n,start+12*n).reshape(-1,3)
    axis=abs(normal).argmax(axis=1)
    if zone=='glass':
        # Keep front, rear and side panes separate. Thin edges have their
        # own projection, with no wiper pattern.
        chart=np.where(axis==2,np.where(xyz[:,2]>0,27,28),29+axis)
    else:
        chart=3*zone+axis
    triangles=np.frombuffer(raw,'<u2',count,60).reshape(-1,3)
    assert not np.ptp(chart[triangles],axis=1).any(),key
    coords=np.take_along_axis(xyz,AXES[axis],axis=1)
    return path,raw[:start+24*n],normal,chart,coords,axis,triangles,xyz


def install(mesh, bounds):
    path,head,normal,chart,coords,axis,triangles,xyz=mesh
    low,high=bounds[chart,0],bounds[chart,1]
    tile=np.column_stack((chart%8,chart//8))
    uv=(tile*SIDE + BORDER+(coords-low)/(high-low)*(SIDE-2*BORDER))/(WIDTH,HEIGHT)
    # GIANTS uses bottom-left origin for UV. The DDS rows are reversed
    # once at export. Always use positive V on the exposed faces.
    assert np.isfinite(uv).all() and uv.min()>0 and uv.max()<1
    u,v=np.eye(3)[AXES[axis]].transpose(1,0,2)
    tangent=np.cross(v,normal)
    sign=np.sign((u*tangent).sum(axis=1))
    tangent*= (sign/np.linalg.norm(tangent,axis=1))[:,None]
    frame=np.column_stack((tangent,sign)).astype('<f4')
    assert np.allclose((normal*tangent).sum(axis=1),0,atol=1e-5)
    assert np.allclose(np.linalg.norm(tangent,axis=1),1)
    p,q,r=triangles.T
    surface=np.linalg.norm(np.cross(xyz[q]-xyz[p],xyz[r]-xyz[p]),axis=1).sum()
    du,dv=uv[q]-uv[p],uv[r]-uv[p]
    area=abs(du[:,0]*dv[:,1]-du[:,1]*dv[:,0]).sum()
    assert area>0 and surface>0
    data=bytearray(head)
    struct.pack_into('<I',data,28,131)
    struct.pack_into('<f',data,52,float(np.sqrt(area/surface)))
    path.write_bytes(data+frame.tobytes()+uv.astype('<f4').tobytes()+bytes(4))


def noise(rng,n,m):
    # Smoothly interpolate a repeatable field for mud spots and runoff.
    grid=rng.uniform(-1,1,(n+1,m+1))
    def weights(size):
        s=np.arange(SIDE)*size/SIDE
        i=s.astype(int)
        t=s-i
        return i,t*t*(3-2*t)
    i,fy=weights(n)
    j,fx=weights(m)
    row=grid[:,j]*(1-fx)+grid[:,j+1]*fx
    return row[i]*(1-fy[:,None])+row[i+1]*fy[:,None]


def mask(chart, bounds):
    rng=np.random.default_rng(32000+chart)
    low,high=bounds
    fraction=(np.arange(SIDE)+.5-BORDER)/(SIDE-2*BORDER)
    x,y=np.meshgrid(fraction,fraction)
    u=low[0]+x*(high[0]-low[0])
    v=low[1]+y*(high[1]-low[1])
    broad=noise(rng,8,11)
    grain=noise(rng,61,72)
    fine=rng.uniform(-1,1,x.shape)
    streaks=noise(rng,5,85)
    edge=np.clip(1-26*np.minimum.reduce([x,y,1-x,1-y]),0,1)
    if chart>=27:
        # Keep the driver's sight line clearer without painting permanent
        # droplets or a dark stripe onto the window. No scratches on glass.
        dirt=.145+.125*edge+.031*streaks+.034*grain+.018*fine
        if chart in (27,28):
            wiper=FRONT if chart==27 else BACK
            r=np.hypot(u,wiper.height-v)
            arc=np.arctan2(abs(u),wiper.height-v)
            margin=np.minimum.reduce([r-wiper.inner,wiper.outer-r,
                                       r*(np.radians(wiper.angle)-arc)])
            dirt*=1-.83*np.clip(.5+margin/.014,0,1)
        wear=np.zeros_like(dirt)
    else:
        zone,axis=divmod(chart,3)
        # Chassis, threshold, front and rear wings, bed, bonnet, cab,
        # roof equipment and wiper hardware. Horizontal surfaces use XZ.
        # Dirt builds up nonlinearly. High spots must respond early in a
        # dry field, with intact paint between them even at medium load.
        if axis==1:
            # Top faces have no height coordinate in this projection.
            base=(.77,.84,.71,.74,.62,.48,.30,.24,.14)[zone]
            exposure=(.8,1,.75,.85,.58,.30,.08,0,0)[zone]
        else:
            base=(.71,.76,.63,.66,.54,.49,.33,.23,.14)[zone]
            exposure=np.clip((2.62-v)/1.15,0,1)
            base=base+exposure*(.15,.12,.21,.18,.16,.24,.31,.06,0)[zone]
        dirt=base+.145*broad+.093*grain+.045*fine+.08*edge
        if axis!=1:
            dirt+=.05*streaks
        if zone<=6:
            # Break up the dust with clusters of small high-retention spots.
            # A separate noise stream keeps wear and chip locations unchanged.
            clusters=noise(np.random.default_rng(62500+chart),21,31)
            flecks=np.clip((.50*fine+.34*grain+.32*clusters-.32)*2.6,0,1)
            dirt+=exposure*(.085*clusters+.36*flecks)
        # Short diagonal scratches mixed with chipped edges and scuffing.
        # Red is susceptibility only. New paint stays intact at wear=0.
        wear=np.zeros_like(dirt)
        for _ in range((62,86,58,56,52,32,22,12,8)[zone]):
            px,py=rng.uniform(0,1,2)
            angle=rng.normal(0,.37)
            a,b=np.cos(angle),np.sin(angle)
            dx,dy=x-px,y-py
            score=((a*dx+b*dy)/rng.uniform(.009,.058))**2+((-b*dx+a*dy)/.0038)**2
            wear=np.maximum(wear,np.clip(1.25-score,0,1)*rng.uniform(.28,.92))
        wear=np.maximum(wear,edge*np.clip(1.2*grain+.56*fine-.22,0,.92))
        if zone in (0,1,2,3,4):
            wear=np.maximum(wear,np.clip(.75*grain+.48*fine-.62,0,.6))
    # LS25 vehicleShader expects wear, ambient occlusion, dirt/snow.
    return (np.clip(np.stack([wear,np.ones_like(dirt),dirt],axis=2),0,.985)*255).round().astype('u1')


def bake():
    shapes=json.loads(Path('weather-shapes.json').read_text())
    meshes=[read(k,z) for k,z in shapes.items()]
    bounds=np.zeros((32,2,2))
    atlas=np.zeros((HEIGHT,WIDTH,3),dtype='u1')
    atlas[:,:,1]=255
    for i in range(31):
        points=np.concatenate([coords[ids==i] for _,_,_,ids,coords,*_ in meshes])
        if not len(points):
            continue
        lo,hi=points.min(axis=0),points.max(axis=0)
        bounds[i]=lo,np.maximum(hi,lo+.01)
        tile=mask(i,bounds[i])
        tile[:,:,1]=255
        row,col=divmod(i,8)
        atlas[row*SIDE:(row+1)*SIDE,col*SIDE:(col+1)*SIDE]=tile
    for mesh in meshes:
        install(mesh,bounds)
    Path('weather.rgb').write_bytes(atlas[::-1].tobytes())
    Path('weather-bounds.json').write_text(json.dumps(bounds.tolist()))


if __name__=='__main__':
    bake()
