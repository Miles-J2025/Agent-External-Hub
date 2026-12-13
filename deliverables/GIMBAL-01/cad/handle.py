"""Handle, isolated pack, accessible power exit and yaw interface."""
from kernel import *
from joints import motor


def handle(m,origin):
    t=m.p['motor']
    L=t['length']
    b=-L-5
    m.space('H','H_',frame(origin))
    cuts=[]
    for i,(x,y) in enumerate(grid(13,25)):
        cuts.append(m.insert(f'neck_nut{i}',(x,y,b),Z,through=True))
    motor(m,'Y',origin,X,Z,'H',extra_cuts=cuts)
    m.space('H','H_',frame(origin))
    top=b-18
    bottom=top-122
    flange=box((0,0,top-2.5),(46,61,5),6)
    outer=box((0,0,(bottom+top-5)/2),(40,33,117),6)
    lower=box((0,0,bottom+7),(45,38,14),6)
    saddle=box((21.5,0,top-17),(4,22,32),1.5,X)
    cav=box((0,0,(bottom+top)/2),(34,27,124),3.5)
    cuts=[cav]
    for i,(x,y) in enumerate(grid(13,25)):
        # Separate solid compression sleeves, length 18. Do not rely on screw friction.
        m.ring(f'neck_post{i}',(x,y,top),Z,8,3.4,18,'铝隔柱 Ø8×18','plastic',2.7)
        cuts.append(hole((x,y,top-5),Z,3.5,5))
        m.ring(f'neck_ws{i}',(x,y,top-6),Z,8,3.2,1,'M3 垫 Ø8×1')
        m.screw(f'neck{i}',(x,y,top-6),Z,3,28,stage='neck')
    floor=box((0,0,bottom-2),(45,38,4),6)
    for i,(x,y) in enumerate(grid(18.3,14.8)):
        cuts.append(m.insert(f'floor_nut{i}',(x,y,bottom),Z))
        floor=floor.cut(hole((x,y,bottom-4),Z,3.5,4))
        m.ring(f'floor_ws{i}',(x,y,bottom-4.5),Z,7,3.2,.5,'M3 垫 Ø7×0.5')
        m.screw(f'floor_b{i}',(x,y,bottom-4.5),Z,3,8,stage='floor')
    # XT30 lead exits sideways, upper slots accept a strain relief tie.
    cuts.append(box((19,0,top-24),(12,15,14),3,X))
    for i in (-1,1):
        cuts.append(box((19,i*7,top-11),(12,3,6),1,X))
    # Wrist strap tunnel isolated from the pack.
    loop=box((0,-22,bottom+7),(16,10,14),3,X)
    cuts.append(slot((-9,-22,bottom+7),X,Z,2,4.5,18))
    # Paired ramps form positive axial stops above the padded battery.
    # The 12 mm centre channel remains open for the separated leads.
    end=bottom+9+m.p['pack']['height']
    stops=[]
    for s in (-1,1):
        poly=[(s*14,end),(s*6,end),(s*6,end+2),(s*14,end+10)]
        stops.append(cq.Workplane('YZ',origin=(-14,0,0)).polyline(poly).close().extrude(28).val())
    m.printed('grip',cut(join([outer,flange,loop,lower,saddle]+stops),cuts),'H02_grip','穿带手柄与侧出线口',-Z,True,wall=1.2)
    m.printed('floor',floor,'H03_door','电池仓底盖',wall=1.6)
    bat=m.p['pack']
    w,d,h=(bat[k] for k in ('width','thickness','height'))
    assert w<=32 and d<=25 and h<=65
    z=bottom+4+h/2
    m.add('battery',box((0,0,z),(w,d,h),2),'pack',bat['mass_g'],'3S XT30 850 mAh',role='battery')
    # Closed-cell liners: no bolt tip projects into the swept battery volume.
    for j in (-1,1):
        for ax,c,sz in [('x',(j*(17+w/2)/2,0,z),(17-w/2,d-4,h-8)),
                        ('y',(0,j*(13.5+d/2)/2,z),(w-4,13.5-d/2,h-8))]:
            foam=box(c,sz)
            m.add(f'foam_{ax}{j}',foam,'pad',foam.Volume()*.00009,'自粘闭孔泡棉',role='pad')
    for j,sz in enumerate((4,5)):
        foam=box((0,0,bottom+2 if j==0 else bottom+4+h+sz/2),(w-4,d-4,sz),1)
        if j:
            foam=foam.cut(box((w/2-5,0,bottom+4+h+sz/2),(10,12,sz+2)))
        m.add('foam_end'+str(j),foam,'pad',foam.Volume()*.00009,'底垫或上挡泡棉',role='pad')
    # External service connector is strapped to the grip, not embedded in the cell bay.
    m.add('isolator',box((29,0,top-17),(11,13,21),2,Z),'index',5.5,'XT30 拔插隔离点',role='power')
