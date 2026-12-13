"""Pitch fork and yaw frame. X right, Y toward scene, Z up."""
from kernel import *
from joints import motor


def pitch(m):
    a=m.p['mechanism']
    t=m.p['motor']
    L=t['length']
    B=a['bridge_half']
    py,pz=a['pitch_y'],a['pitch_z']
    assert abs(py)<=6 and abs(pz)<=2
    assert 103<=B<=109
    s=-L-20
    # In R coordinates u=X, v=-Z, w=Y.
    ext=[]
    cuts=[]
    for sign in (-1,1):
        cx=sign*(B+28)/2
        ext.append(box((cx,0,-L+1.5),(B-28,34,13),2))
        ext.append(box((sign*(B-9),0,-L-11.5),(18,36,33),3,X))
        cuts.append(box((sign*58,0,-L+2),(41,16,19),6))
        # Shoulder set back to clear the pitch output bolts over the Y slide.
        cuts.append(box((sign*(B-6),0,-L+7),(18,44,28)))
        for i,v in enumerate((-11,11)):
            m.space('P','P_',frame(ZERO,X,Y))
            cuts.append(m.insert(f'side_nut{sign}_{i}',(sign*B,v,s),-sign*X))
    motor(m,'R',(0,0,0),X,Y,'P',ext,cuts,up=Z,support=True)
    m.space('P','P_')
    for sign in (-1,1):
        side='left' if sign==-1 else 'right'
        inner=sign*B
        outer=sign*(B+8)
        # The side panels travel with the pitch pivot in Y. The beam slides fore/aft.
        y0,y1=s+py-15,py+29
        part=box((sign*(B+4),(y0+y1)/2,0),(8,y1-y0,56),8,X)
        holes=[]
        for i,z in enumerate((-11,11)):
            holes.append(slot((inner,s+py,z),sign*X,Y,7,3.5,8))
            m.ring(f'{side}_ws{i}',(outer,s,z),sign*X,8,3.2,.5,'M3 加大垫 Ø8×0.5')
            m.screw(f'{side}_beam{i}',(outer+sign*.5,s,z),-sign*X,3,12,stage='side')
        if sign==1:
            for i,(u,v) in enumerate(grid(17,17)):
                holes.append(slot((inner,py+u,-v),X,Z,3,3.5,8))
                m.ring(f'pitch_ws{i}',(inner,py+u,pz-v),-X,8,3.2,.5,'M3 加大垫 Ø8×0.5')
                m.screw(f'pitch_fix{i}',(inner-.5,py+u,pz-v),X,3,12,stage='pitch_before_beam')
        else:
            holes.append(slot((inner,py,0),-X,Z,3,5.6,8))
            for z in [-17,17]:
                holes.append(box((-B-4,py-1,z),(10,34,10),4,X))
        holes.append(box((sign*(B+4),py-28,0),(10,7,36),2,X))
        if sign==1:
            holes.append(box((B+4,py,0),(10,28,15),4,X))
        code,label=('P02_driver','俯仰调平板') if sign>0 else ('P03_idler','从动端调平板')
        m.printed(side,cut(part,holes),code,label,sign*X)
    # Shoulder uses the smooth part of a partially threaded M5 cap screw.
    c=np.array([-B,py,pz])
    for i,j in enumerate((-1,8)):
        m.ring(f'axle_w{i}',c-j*X,-X,15,5.3,1,'M5 大垫 Ø15×1')
    for i,j in enumerate((9,19)):
        m.ring(f'axle_s{i}',c-j*X,-X,7,5.1,5,'M5 内圈隔套 Ø7×5','steel',7.85)
    m.ring('axle_w2',c-24*X,-X,10,5.3,1,'M5 垫 Ø10×1')
    m.screw('axle',c+X,-X,5,35,'cap','axle_before_phone')
    nut=hexagon(c-25*X,-X,8,5).cut(hole(c-25*X,-X,5.05,5))
    m.add('axle_nut',nut,'steel',1.55,'M5 防松螺母')
    m.ring('bearing_in',c-14*X,-X,7.6,5.02,5,'625 内圈','steel',7.85,role='bearing')
    m.space('Y','Y_')
    m.add('bearing_out',tube(c-14*X,-X,16,7.65,5),'steel',3.9,'625-2Z 外圈与滚动体',role='bearing')


def legs(m):
    a=m.p['mechanism']
    L=m.p['motor']['length']
    B,H=a['bridge_half'],a['pivot_height']
    py,pz=a['pitch_y'],a['pitch_z']
    # Local P coordinates u=Y, v=-Z, w=-X. Upper disk carries the pitch stator.
    o=np.array((B+13,py,pz))
    loc=frame(o,Y,-X)
    bottom=H-25
    xright=B+13+L
    m.space('Y','Y_',loc)
    ext=[box((0,(bottom+17)/2,-L-2.5),(48,bottom-17,5),3),
         box((0,bottom-10,-L-6),(48,20,16),2,Y)]
    for sign in (-1,1):
        ext.append(box((sign*20,(bottom+31)/2,-L-6),(8,bottom-31,16),1.5,Y))
    holes=[box((0,60,-L-2),(24,34,28),7)]
    for i,u in enumerate((-14,14)):
        holes.append(m.insert(f'right_foot_nut{i}',(u,bottom,-L-6),-Y,4))
    motor(m,'P',o,Y,-X,'Y',ext,holes,up=Z,support=True)
    # Left bearing support, mounted controller on outer face.
    m.space('Y','Y_',frame((-B,py,pz)))
    base=[box((-15.5,0,-(bottom-24)/2),(7,64,bottom+24),8,X),
          box((-19,0,-bottom+10),(16,64,20),2,Y)]
    for sign in (-1,1):
        base.append(box((-19,sign*29,-(bottom+15)/2),(12,6,bottom-15),1.5,Z))
    cuts=[hole((-19,0,0),X,12,7),cyl((-19.2,0,0),X,16.1,5.2),
          box((-15.5,0,-52),(22,28,45),6,X)]
    for i,u in enumerate((-14,14)):
        cuts.append(m.insert(f'left_foot_nut{i}',(-19,u,-bottom),Z,4))
    cap=tube((-22,0,0),X,34,12,3)
    for i,y in enumerate((-12.6,12.6)):
        cap=cap.cut(hole((-22,y,0),X,3.5,3))
        cuts.append(m.insert(f'bearing_nut{i}',(-19,y,0),X))
        m.screw(f'bearing_bolt{i}',(-23,y,0),X,3,8,stage='outer')
        m.ring(f'bearing_ws{i}',(-23,y,0),X,8,3.2,1,'M3 垫 Ø8×1')
    m.printed('bearing_retainer',cap,'Y03_retainer','从动轴承压盖',X)
    # The Extended PCB has components on both faces. Reserve their swept outlines.
    cz=-54
    board=box((-29.8,0,cz),(1.6,50,50),1,X)
    outer=box((-34.8,0,cz),(8.4,50.32,50.96),2,X)
    inside=box((-27.3,0,cz),(3.4,50.32,50.96),2,X)
    void=[]
    for i,(y,v) in enumerate(grid(22.5,22.5)):
        z=cz+v
        cuts.append(m.insert(f'main_nut{i}',(-19,y,z),X,2.5))
        m.ring(f'main_post{i}',(-29,y,z),X,5.5,2.7,10,'M2.5 尼龙隔柱 10','plastic',1.14)
        m.screw(f'main_bolt{i}',(-30.6,y,z),X,2.5,14,stage='outer')
        void.append(hole((-40,y,z),X,6.4,16))
        board=board.cut(hole((-30.6,y,z),X,3.1,1.6))
    m.add('control',join([board,cut(inside,void),cut(outer,void)]),'pcb',22,
          'SimpleBGC Extended 1.10.1',role='controller')
    m.printed('left',cut(join(base),cuts),'Y02_left','左立臂与控制板座',-X,support=True)
    return -B-19,xright+6


def base(m,foot):
    a=m.p['mechanism']
    x,y=a['yaw_x'],a['yaw_y']
    py,pz=a['pitch_y'],a['pitch_z']
    z=pz-a['pivot_height']
    assert 9<=x<=27 and abs(y)<=5
    m.space('Y','Y_',frame((0,py,z)))
    # Two orthogonal pairs of slots. Datum 18 mm right of the roll centreline.
    deck=box((x,0,9),(156,60,8),9)
    ribs=[]
    for s in (-1,1):
        for k in (-1,1):
            ribs.append(box((x+k*49,s*27,18),(46,4,10),1.8))
    deck=join([deck]+ribs)
    neg=[box((x,0,9),(21,38,10),6)]
    for k in [-1,1]:
        neg.append(box((x+51*k,0,9),(36,14,10),5))
    for i,(u,v) in enumerate(grid(17,17)):
        neg.append(slot((x+u,v,5),Z,Y,6,3.5,8))
        m.ring(f'yaw_ws{i}',(x+u,y+v,13),Z,8,3.2,.5,'M3 加大垫 Ø8×0.5')
        m.screw(f'yaw_fix{i}',(x+u,y+v,13.5),-Z,3,12,stage='deck')
    for k,xc in enumerate(foot):
        left=k==0
        x0,x1=(xc-11,-13) if left else (49,xc+11)
        arm=box(((x0+x1)/2,0,19),(x1-x0,48,12),5)
        # Raised flanges stiffen the long unsupported section without thickening slot floors.
        a0,a1=(xc+11,x1-6) if left else (x0+6,xc-11)
        arm=join([arm]+[box(((a0+a1)/2,t*21.5,28),(a1-a0,4,6),1.6) for t in (-1,1)])
        holes=[]
        for i,v in enumerate((-14,14)):
            holes.append(hole((xc,v,13),Z,4.5,12))
            m.ring(f'foot_w{k}_{i}',(xc,v,12.2),Z,9,4.3,.8,'M4 垫 Ø9×0.8')
            m.screw(f'foot_b{k}_{i}',(xc,v,12.2),Z,4,18,stage='foot')
        # One longitudinal slot on each side of the arm. Two bolts per slot.
        for i,v in enumerate((-14,14)):
            mid=-37 if left else 73
            holes.append(slot((mid,v,13),Z,X,19,3.5,12))
            for j,u in enumerate((-8,8)):
                pos=mid+x-18+u
                neg.append(m.insert(f'slide_nut{k}_{i}{j}',(pos,v,13),-Z))
                m.ring(f'slide_w{k}_{i}{j}',(pos,v,25),Z,8,3.2,.5,'M3 加大垫 Ø8×0.5')
                m.screw(f'slide_b{k}_{i}{j}',(pos,v,25.5),-Z,3,16,stage='deck')
        lo,hi=(xc+16,-65) if left else (101,xc-16)
        if hi-lo>17:
            holes.append(box(((lo+hi)/2,0,19),(hi-lo,23,14),6))
        m.printed('arm'+str(k),cut(arm,holes),('Y05_L','Y06_R')[k],('左底梁','右底梁')[k])
    m.printed('deck',cut(deck,neg),'Y04_deck','航向双向滑台')
    return (x,py+y,z)
