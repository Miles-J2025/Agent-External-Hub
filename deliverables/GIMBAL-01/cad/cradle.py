"""Innermost carriage. Landscape only; clamp onto a rigid lipped shell."""
from kernel import *


def cradle(m):
    a=m.p['mechanism']
    p=m.p['phone']
    L=p['length']+2*p['case_side']
    W=p['width']+2*p['case_side']
    T=p['thickness']+p['case_front']+p['case_back']
    x=a['roll_x']
    z=a['roll_z']
    front=13+a['pad_front']
    back=front+T
    hz=W/2
    xmin,xmax=a['jaw_centres']
    assert abs(x)<=5 and abs(z)<=1 and abs(z)+abs(W-78.28)/2<=3.8
    assert 2.8<=a['pad_front']<=5 and .5<=a['pad_lip']<=2
    assert 160<=L<=171 and 8.5<=T<=14
    assert xmin+10 < -p['length']/2+p['buttons_from_top'][0]-1
    assert hz-3.5 > abs(p['lens_z'])+p['lens_diameter']/2+1
    m.space('R','R_',frame((x,0,0)))
    # Rear plate facing the observer, between phone and drive face.
    plate=[box((0,9,0),(L+10,8,64),6,Y)]
    neg=[]
    for i,(u,v) in enumerate(grid(17,17)):
        neg.append(slot((u,5,v),Y,X,7,3.5,8))
        m.ring(f'slide_washer{i}',(u-x,13,v),Y,8,3.2,.5,'M3 加大垫 Ø8×0.5')
        m.screw(f'slide_bolt{i}',(u-x,13.5,v),-Y,3,12,stage='phone_off')
    # Ports for service, wrist leash and mass relief. Keep webs around bolt slots.
    neg += [box((0,9,0),(43,10,17),5,Y),
            box((-39,9,0),(17,10,47),5,Y)]
    for sgn in (-1,1):
        neg.append(box((44,9,sgn*22),(10,10,12),3,Y))
        neg.append(slot((sgn*(L/2-4),5,0),Y,Z,5,4,8))
    for i,(u,v) in enumerate(grid(1,1)):
        bx=u*(L/2+3)
        plate.append(box((bx,(back+11)/2,v*18),(4,back-15,12),1.4,Y))
        m.pad(f'end_pad{i}',(u*(L/2+.5),front+4,v*18),(1,7,10))
    for j,cx in enumerate((xmin,xmax)):
        neg.append(box((cx,9,0),(14,10,23),4,Y))
        for k,side in enumerate((-1,1)):
            ident=f'jaw{j}{k}'
            gap=hz+a['pad_edge']
            edge=z+side*gap
            # Four independent hooks. Mount screws slide vertically; back lips catch the phone.
            tip=back+a['pad_lip']
            blade=box((cx,2.75,edge+side*((5-26)/2)),(20,4.5,31))
            bridge=box((cx,(tip+4+.5)/2,edge+side*2.5),(20,tip+4-.5,5))
            lip=box((cx,tip+2,edge-side*2),(20,4,5))
            cuts=[]
            for r,ux in enumerate((cx-5,cx+5)):
                seated=(ux,5,side*23)
                neg.append(m.insert(f'{ident}_nut{r}',seated,Y))
                cuts.append(slot((ux,.5,edge-side*17.14),Y,Z,4,3.5,4.5))
                m.ring(f'{ident}_washer{r}',(ux,0,side*23),Y,7,3.2,.5,'M3 垫 Ø7×0.5')
                m.screw(f'{ident}_bolt{r}',(ux,0,side*23),Y,3,8,stage='clamp')
            hook=cut(join([blade,bridge,lip]),cuts)
            m.printed(ident,hook,'R02_hook','可调包边夹爪',X if side>0 else -X)
            m.pad(ident+'_front',(cx,(13+front)/2,z+side*27.5),(18,front-13,7))
            m.pad(ident+'_lip',(cx,back+a['pad_lip']/2,edge-side*2.8),(17,a['pad_lip'],3))
            m.pad(ident+'_edge',(cx,(front+back)/2,edge-side*a['pad_edge']/2),(17,T-1,a['pad_edge']))
    # CAN IMU is secured with two screws through the real horizontal pair, rotated 90 degrees.
    center=42
    pcb=box((center,-3.3,0),(25,1.6,25),1.5,Y)
    top=box((center,-7.2,0),(23,6.2,23),1,Y)
    rear=box((center,-1.97,0),(23,1.06,23),1,Y)
    keep=[]
    for i,dz in enumerate((-7.1,7.1)):
        neg.append(m.insert(f'imu_nut{i}',(center,5,dz),Y,2.5))
        m.ring(f'imu_post{i}',(center,-2.5,dz),Y,5.5,2.7,7.5,'M2.5 尼龙隔柱 7.5','plastic',1.14)
        m.screw(f'imu_bolt{i}',(center,-4.1,dz),Y,2.5,12,stage='sensor_off')
        pcb=pcb.cut(hole((center,-4.1,dz),Y,3.1,1.6))
        keep.append(hole((center,-10.3,dz),Y,6.5,10))
    board=join([pcb,cut(top,keep),cut(rear,keep)])
    m.add('imu',board,'pcb',4,'BaseCam CAN IMU Rev.C',role='sensor')
    m.printed('tray',cut(join(plate),neg),'R01_tray','带端挡的横滚滑板',Y,wall=2)
    m.space('R','R_',frame((x,0,z)))
    cy=(front+back)/2
    lens=-p['length']/2+p['lens_from_top']
    buttons=[s-p['length']/2 for s in p['buttons_from_top']]
    # Mass is concentrated in the phone envelope, including bump, case and keys.
    m.add('device',box((0,cy,0),(L,T,W),8,Y),'phone',p['mass_g']+p['case_mass_g'],
          '手机与保护壳',role='phone',cg=(p['com_x'],cy+p['com_y'],p['com_z']))
    m.add('camera',cyl((lens,back,p['lens_z']),Y,p['lens_diameter'],p['lens_height']),
          'lens',0,'镜头禁入区',role='phone')
    m.add('buttons',box((sum(buttons)/2,cy,hz+p['buttons_height']/2),
          (buttons[1]-buttons[0],T*.55,p['buttons_height'])),'wire',0,'上沿禁压区',role='phone')
    m.add('usb',box((L/2+3,cy,0),(6,p['usb_height'],p['usb_width'])),
          'index',0,'USB 空口保留',role='reserve')
