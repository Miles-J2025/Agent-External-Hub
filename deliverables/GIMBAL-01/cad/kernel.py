"""GIMBAL-01 solid construction, placement, and hardware bookkeeping (mm, g)."""
from dataclasses import dataclass
from math import sin, cos, radians, pi
from pathlib import Path
import json
import csv
import numpy as np
import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
X, Y, Z = np.eye(3)
ZERO = np.zeros(3)
RGB = {'R':'DA8349','P':'469D99','Y':'36638C','H':'384758',
       'motor':'293342','rotor':'515F6F','steel':'A7B4BF','brass':'CCA25E',
       'pad':'393C47','phone':'A5B4C6','glass':'122538','pcb':'25735C',
       'wire':'D45344','pack':'507A9C','screen':'20405E','lens':'244258',
       'index':'ECB951','plastic':'8796A7'}


def read(file=None):
    return json.loads(Path(file or ROOT/'cad/parameters.json').read_text(encoding='utf8'))


def frame(o=ZERO, u=X, normal=Z):
    return cq.Plane(origin=tuple(o), xDir=tuple(u), normal=tuple(normal)).location


def axis(v):
    return int(np.argmax(np.abs(v)))


def offset(p,d,v):
    return np.asarray(p)+d*np.asarray(v)


def box(c, dims, r=0, along=Z):
    s = cq.Workplane().box(*[float(a) for a in dims])
    if r:
        s = s.edges('|'+('XYZ'[axis(along)])).fillet(float(r))
    return s.val().translate(tuple(c))


def cyl(p, v, d, length):
    return cq.Solid.makeCylinder(float(d)/2,float(length),tuple(p),tuple(v))


def hole(p,v,d,length,extra=0.15):
    return cyl(offset(p,-extra,v),v,d,length+extra*2)


def tube(p,v,d,inner,length):
    return cyl(p,v,d,length).cut(hole(p,v,inner,length))


def slot(p, v, along, travel, d, length):
    """Obround cut starting at p, total centre travel = 2 * travel."""
    assert axis(v)!=axis(along) and travel>0
    sizes=np.full(3,float(d))
    sizes[axis(along)]=2*travel
    sizes[axis(v)]=length+.30
    return join([box(offset(p,length/2,v),sizes),
                 hole(offset(p,-travel,along),v,d,length),
                 hole(offset(p,travel,along),v,d,length)])


def join(shapes):
    return shapes[0].fuse(*shapes[1:]).clean() if len(shapes)>1 else shapes[0]


def cut(s, negatives):
    return s.cut(*negatives).clean() if negatives else s


def grid(a,b):
    return [(i*a,j*b) for i in (-1,1) for j in (-1,1)]


def at(r, deg):
    return (r*cos(radians(deg)),r*sin(radians(deg)))


def hexagon(p, v, flat, length):
    u=X if axis(v)!=0 else Y
    s=cq.Workplane('XY').polygon(6,flat*2/np.sqrt(3)).extrude(length).val()
    return s.moved(frame(p,u,v))


def upright(s,up):
    """Build Z follows up. Return rigidly reoriented solid resting at Z=0."""
    k=axis(up)
    if k==0: s=s.rotate((0,0,0),(0,1,0),-90*up[0])
    if k==1: s=s.rotate((0,0,0),(1,0,0),90*up[1])
    if k==2 and up[2]<0: s=s.rotate((0,0,0),(1,0,0),180)
    b=s.BoundingBox()
    return s.translate((-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin))


@dataclass
class Item:
    name: str
    group: str
    shape: cq.Shape
    color: str
    mass: float
    label: str
    code: str = ''
    role: str = 'hardware'
    cg: object = None
    def centre(self):
        if self.cg is not None:
            return np.asarray(self.cg)
        return np.array(self.shape.Center().toTuple())


class Machine:
    def __init__(self,p):
        self.p=p
        self.items=[]
        self.meshes={}
        self.axes={}
        self.tools=[]
        self.key=set()
        self.routes=[]
        self.prefix=''
        self.loc=frame()
        self.G='H'
        self.inserts={}
        self.fit=p['print']['insert_bore']
        self.holes=[]
        self.preload=[]
        self.trim={}

    def space(self,group,prefix='',loc=None):
        self.G=group
        self.prefix=prefix
        self.loc=frame() if loc is None else loc

    def global_point(self,p):
        return np.array(cq.Vertex.makeVertex(*p).moved(self.loc).Center().toTuple())

    def add(self,name,s,color,mass,label,code='',role='hardware',cg=None,group=None):
        uid=self.prefix+name
        if uid in self.key:
            raise ValueError(uid)
        self.key.add(uid)
        it=Item(uid,group or self.G,s.moved(self.loc),color,float(mass),label,code,role,
                None if cg is None else self.global_point(cg))
        self.items.append(it)
        return it

    def printed(self,name,s,code,label,up=Z,support=False,wall=2.0,color=None):
        s=s.clean()
        if len(s.Solids())!=1 or not s.isValid():
            raise ValueError((name,len(s.Solids()),s.isValid()))
        if code not in self.meshes:
            stl=upright(s,up)
            if code=='P01_bridge':
                # Leave room for generated supports on a 220 mm square bed.
                stl=stl.rotate((0,0,0),(0,0,1),45)
            self.meshes[code]=(stl, label, 'auto' if support else 'off',wall)
        else:
            assert abs(s.Volume()-self.meshes[code][0].Volume())<0.001,code
        density=self.p['print']['mat_density_g_cm3']
        return self.add(name,s,color or self.G,s.Volume()*density*.0008,label,code,'print')

    def screw(self,uid,p,v,d,l,kind='button',stage='open',tool=38):
        """p is the bearing surface, v points into material. Flat screw length includes head."""
        p,v=np.array(p),np.array(v)
        od,h,key={2:(3.8,1.2,1.3),2.5:(4.7,1.5,1.5),3:(5.7,1.65,2),
                  4:(7.6,2.2,2.5),5:(8.5,5,4)}[d]
        if kind=='flat':
            od,h,key=6.0,1.5,2.0
            head=cq.Solid.makeCone(od/2,d/2,h,tuple(p),tuple(v))
            body=cyl(p+h*v,v,d,l-h)
            top=p
        else:
            head=cyl(p-h*v,v,od,h)
            body=cyl(p,v,d,l)
            top=p-h*v
        s=head.fuse(body).cut(hexagon(top-.05*v,v,key,h*.62+.05))
        self.tools.append((self.prefix+uid,self.global_point(top),self.global_point(top-v)-self.global_point(top),
                           key*1.16,tool,stage))
        desc={'button':'圆头内六角','flat':'沉头内六角','cap':'圆柱头内六角'}[kind]
        return self.add(uid,s,'steel',s.Volume()*.00785,f'M{d:g}×{l:g} {desc}',role='screw')

    def ring(self,uid,p,v,d,bore,length,label,color='steel',rho=7.85,role='hardware'):
        shape=tube(p,v,d,bore,length)
        return self.add(uid,shape,color,shape.Volume()*rho/1000,label,role=role)

    def insert(self,name,p,v,d=3,through=False):
        b,l={2:(3.2,3),2.5:(3.6,4),3:(self.fit,4),4:(5.6,6)}[d]
        self.inserts[self.prefix+name]=(self.global_point(p),d)
        self.ring(name,p,v,b,d+.06,l,f'M{d:g}×{l} 热熔嵌件','brass',8.5,'insert')
        # On 4/5 mm flanges, bore through instead of leaving a 0.7 mm membrane.
        return cyl(offset(p,-.05,v),v,b,l+(1.25 if through else .35))

    def pad(self,name,c,dims,label='自粘硅胶垫'):
        s=box(c,dims)
        return self.add(name,s,'pad',s.Volume()*.0011,label,role='pad')

    def apply_mass(self,file):
        with Path(file).open(encoding='utf8') as f:
            tab={r['part']:float(r['model_g']) for r in csv.DictReader(f)}
        for it in self.items:
            if it.code:
                it.mass=tab[it.code]

    def by_name(self,name):
        return next(i for i in self.items if i.name==name)
