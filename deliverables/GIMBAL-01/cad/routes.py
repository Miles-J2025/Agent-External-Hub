"""Wireway centre lines, lengths and bends. No electromagnetic or spring model."""
import math
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq
from scipy.spatial.transform import Rotation


@dataclass
class Route:
    key: str
    group: str
    radius: float
    gram_m: float
    xyz: np.ndarray
    joint: str = ''

    def length(self):
        return float(np.linalg.norm(np.diff(self.xyz,axis=0),axis=1).sum())

    def bend(self):
        a=np.diff(self.xyz,axis=0)
        b,c=a[1:],a[:-1]
        mag=lambda v:np.linalg.norm(v,axis=1)
        area2=mag(np.cross(b,c))
        if not len(area2) or max(area2)<1e-7: return 1e6
        return float(np.min(mag(b)*mag(c)*mag(b+c)/(2*np.maximum(area2,1.e-14))))


def rot(axis,angle,point):
    o,n=axis
    return Rotation.from_rotvec(np.deg2rad(angle)*np.array(n)).apply(np.array(point)-o)+o


def bow(p,q,L,normal):
    """Minor or major circular arc of fixed length. Normal selects sag direction."""
    a,b=np.asarray(p),np.asarray(q)
    chord=np.linalg.norm(b-a)
    assert 1<chord<L-.2
    e=(b-a)/chord
    f=normal-e*np.dot(e,normal)
    f=f/np.linalg.norm(f)
    half=brentq(lambda h: math.sin(h)/h-chord/L,1.e-7,math.pi)
    r=L/(2*half)
    t=np.linspace(-half,half,1+math.ceil(L/1.5))[:,None]
    return (a+b)/2+r*(np.sin(t)*e+(np.cos(t)-math.cos(half))*f)


def spiral(o,ang):
    """One and a half turns at zero. Both exit radii fixed, constant arc length."""
    n=1.5+ang/360
    s=np.linspace(0.,1.,285)
    a=2*math.pi*n*s
    # Smooth radial accommodation with zero slope at both anchors.
    blend=1-np.cos(math.pi*s)**6
    def helix(d):
        r=51+blend*d
        return np.column_stack((r*np.cos(a),r*np.sin(a),-43+36*s))+o
    target=np.hypot(51*3*math.pi,36)
    err=lambda d:np.linalg.norm(np.diff(helix(d),axis=0),axis=1).sum()-target
    return helix(brentq(err,-28.,40.))


def rounded(points,rad=9.):
    """Polyline with tangent circular bends. Fillet is shortened on close corners."""
    pts=np.array(points,dtype=float)
    out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        u,v=b-a,c-b
        lu,lv=np.linalg.norm(u),np.linalg.norm(v)
        u,v=u/lu,v/lv
        phi=math.acos(np.clip(u@v,-1.,1.))
        if phi<1.e-4:continue
        radius=min(rad,.45*min(lu,lv)/math.tan(phi/2))
        normal=(v-u*np.cos(phi))/np.sin(phi)
        start=b-u*radius*math.tan(phi/2)
        for angle in np.linspace(0,phi,1+max(5,math.ceil(phi*radius/1.5))):
            out.append(start+radius*(math.sin(angle)*u+(1-math.cos(angle))*normal))
    return np.array(out+[pts[-1]])


def routes(p,axes,angle=None):
    angle=angle or {}
    a=p['mechanism']
    B=a['bridge_half']
    x=a['roll_x']+42
    L=p['motor']['length']
    y,z=a['pitch_y'],a['pitch_z']
    o=np.asarray(axes['Y'][0])
    S=lambda *points: np.array(points,dtype=float)
    # Some lines deliberately terminate at a breakout, before the individual plug pigtails.
    start=(x,-7,36)
    end=(40,-L-15,28)
    yield Route('imu_lead','R',1.9,7,S((x,-7,16),start))
    yield Route('roll_loop','P',1.9,7,
                bow(rot(axes['R'],angle.get('R',0),start),end,78,[0,0,1]),'R')
    edge=(-B+12,-L-37,0)
    yield Route('camera_bus','P',3,16,rounded([end,(-B+45,-L-15,28),(-B+30,-L-37,18),edge],12))
    yield Route('roll_spi','P',1.8,7,rounded([(0,-L-10,18),(0,-L-15,28)]))
    yield Route('roll_uvw','P',2,14,rounded([(0,-L+4,27),(0,-L+4,44),(0,-L-15,44),(0,-L-15,28)],8))
    board=(-B-32,y-43,z-54)
    yield Route('pitch_loop','Y',3.5,26,
                bow(rot(axes['P'],angle.get('P',0),edge),board,146,[0,-1,0]),'P')
    yield Route('board_in','Y',3,26,S(board,(-B-32,y-30,z-54)))
    q=B+13+L+10
    h=z-a['pivot_height']+19
    yield Route('pitch_spi','Y',3,18,
                rounded([(q+3,y,z+21),(q-2,y+36,z+21),(q-2,y+36,h),
                         (-B-4,y+36,h),(-B-34,y+45,h+12),
                         (-B-34,y+45,z-54),(-B-34,y+30,z-54)],12))
    yield Route('pitch_uvw','Y',1.9,14,
                rounded([(q-14,y,z+27),(q-14,y+25,z+27),(q-2,y+36,z+12)]))
    yield Route('yaw_power','H',3.3,19,rounded([o+[39,0,-62],o+[51,-14,-55],o+[51,0,-43]]))
    yield Route('yaw_spi','H',2.5,13,rounded([o+[0,-19,-L-11],o+[0,-40,-43],
                                 o+[51,-40,-43],o+[51,0,-43]],10))
    yield Route('yaw_loop','H',3.7,24,spiral(o,angle.get('Y',0)),'Y')
    yield Route('main_feed','Y',3.7,24,
                rounded([o+[-51,0,-7],o+[-51,-42,-7],o+[-67,-42,18],
                         (-B-32,y-43,z-93),board],12))
