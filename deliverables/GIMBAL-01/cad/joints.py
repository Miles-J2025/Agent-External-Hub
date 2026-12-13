"""Identical drive interface on all axes. Local w runs from stator to rotor."""
from math import asin, degrees
from kernel import *
from gauges import bolt_circle


def sensor(m, length):
    e=m.p['encoder']
    b=-length-5
    # Datum of cap's board-facing surface at 13 mm behind stator face.
    face=-length-13
    back=face-4
    fc=face+0.40
    front=fc+e['pcb_thickness']
    chip_top=front+e['chip_height']
    w,h=e['pcb_width'],e['pcb_height']
    mounts=grid(e['pitch_u']/2,e['pitch_v']/2)
    shape=box((0,0,back+2),(46,29,4),3)
    support=[]
    cuts=[]
    for i,(u,v) in enumerate(grid(19,8)):
        support.append(cyl((u,v,face),Z,8,8))
        cuts.append(hole((u,v,back),Z,3.5,12))
        m.screw(f'cap_bolt{i}',(u,v,back),Z,3,16,stage='encoder')
    board=box((0,0,(front+fc)/2),(w,h,e['pcb_thickness']),1)
    boardholes=[]
    for i,(u,v) in enumerate(mounts):
        cuts.append(m.insert(f'pcb_nut{i}',(u,v,face),-Z,2,through=True))
        boardholes.append(hole((u,v,fc),Z,2.6,e['pcb_thickness']))
        m.ring(f'shim{i}',(u,v,face),Z,4.5,2.2,.40,'M2 非磁垫 0.40','plastic',1.15)
        m.screw(f'pcb_bolt{i}',(u,v,front),-Z,2,5,stage='cap_off')
    cuts.append(hole((0,0,back),Z,8,4))
    m.printed('cap',cut(join([shape]+support),cuts),'D02_cap','编码器座',Z,wall=1.8,color='plastic')
    chip=box((0,0,front+e['chip_height']/2),(6.6,5,e['chip_height']))
    m.add('encoder',cut(board,boardholes).fuse(chip),'pcb',2.5,'AS5048A-EK-AB',role='sensor')
    return chip_top


def motor(m,key,origin,u,normal,stationary,extra=None,extra_cuts=None,up=Z,support=False):
    t=m.p['motor']
    e=m.p['encoder']
    geo=m.p['mechanism']
    length=t['length']
    L=length
    d=t['diameter']
    flange=geo['flange_d']
    clearance=t['screw_clearance']
    assert 3.1<=clearance<=3.9 and 4.6<=t['shaft_id']<t['shaft_od']
    assert 0.5<=e['air_gap']<=2.5 and 0.9<=e['chip_height']<=1.6
    assert t['engagement']==3 and 23<=L<=28 and 43<=d<=47
    assert min(t['stator_pcd'],t['rotor_pcd'])>=20 and max(t['stator_pcd'],t['rotor_pcd'])<=25
    # The stop pin and two fences sit outside the bell.
    R, D = geo['stop_radius'],geo['stop_d']
    assert R-D/2-d/2>=1.0 and flange/2-R-D/2>=.5
    alpha=degrees(2*asin(D/(2*R)))
    loc=frame(origin,u,normal)
    m.axes[key]=(np.array(origin),normal)
    m.space(stationary,key+'_',loc)
    base=-L-5
    # B, stationary side. Plate is integral with the adjoining beam / upright.
    pad=cyl((0,0,base),Z,flange,5)
    fixed=[pad]+(extra or [])
    for sign in (-1,1):
        uv=at(R,90+sign*(geo['hard_deg'][key]+alpha))
        fixed.append(cyl((*uv,-L),Z,D,10))
    neg=[hole((0,0,base),Z,14,5)]+(extra_cuts or [])
    for i,(x,y) in enumerate(grid(19,8)):
        neg.append(m.insert('cap_nut'+str(i),(x,y,base),Z,through=True))
    st=[hole((0,0,-L),Z,t['shaft_od']+.10,L*.40)]
    for i,(x,y) in enumerate(bolt_circle(t['stator_pcd'],t['stator_phase_deg'])):
        neg.append(hole((x,y,base),Z,clearance,5))
        st.append(cyl((x,y,-L-.1),Z,3.08,3.7))
        m.screw(f'b_bolt{i}',(x,y,base),Z,3,8,stage='cap_off')
    s=cut(join(fixed),neg)
    code,label={'R':('P01_bridge','俯仰横梁与横滚定子座'),
                'P':('Y01_right','右立臂与俯仰定子座'),
                'Y':('H01_top','航向定子座')}[key]
    m.printed('fixed',s,code,label,up,support,wall=1.8)
    frac=t['rotor_fraction']
    bare=t['mass_g']-t['wire_g']
    s=cut(cyl((0,0,-L),Z,d,L*.39),st)
    m.add('stator',s,'motor',bare*(1-frac),'GBM 定子份额',role='motor')
    # Rotating shaft is a swept envelope. Clearance even if the real shaft is fixed.
    m.ring('shaft',(0,0,-L),Z,t['shaft_od'],t['shaft_id'],L,'电机内轴包络',rho=0,role='motor')
    chip=sensor(m,L)
    m.space(key,key+'_',loc)
    rotor_holes=[hole((0,0,-L*.6),Z,t['shaft_od']+.10,L*.6)]
    rod=geo['rod_d']
    out=[hole((0,0,0),Z,rod+.10,5),cyl((0,0,-.1),Z,t['shaft_od']+2,1.1)]
    for i,(x,y) in enumerate(bolt_circle(t['rotor_pcd'],t['rotor_phase_deg'])):
        out.append(hole((x,y,0),Z,clearance,5))
        # nominal 90 degree M3 flush head. Recut using a 90 degree hand countersink.
        out.append(cq.Solid.makeCone(3.25,1.60,1.65,(x,y,5.05),(0,0,-1)))
        rotor_holes.append(cyl((x,y,.1),-Z,3.08,3.7))
        m.screw(f'a_bolt{i}',(x,y,5),-Z,3,8,kind='flat',stage='before_adapter')
    body=cut(cyl((0,0,-L*.60),Z,d,L*.60),rotor_holes)
    m.add('rotor',body,'rotor',bare*frac,'GBM 转子份额',role='motor')
    for i,(x,y) in enumerate(grid(17,17)):
        out.append(m.insert('a_nut'+str(i),(x,y,5),-Z,through=True))
    disc=join([cyl((0,0,0),Z,flange,5),cyl((0,R,0),-Z,D,19)])
    m.printed('drive',cut(disc,out),'D01_drive','转子连接盘与止挡指',-Z,wall=1.8)
    assert t['shaft_id']-rod>=.8
    # Magnet face and cup are defined by the desired package-face gap.
    pole=chip+e['air_gap']
    magnet_end=pole+e['magnet_h']
    cup_back=pole+.5
    cup_front=-L-.7
    start=magnet_end+.3
    assert cup_front-start>=2.0
    holder=cyl((0,0,cup_back),Z,10,cup_front-cup_back)
    holder=holder.cut(cyl((0,0,cup_back-.1),Z,e['magnet_d']+.16,magnet_end-cup_back+.12))
    holder=holder.cut(hole((0,0,cup_back),Z,rod+.10,cup_front-cup_back))
    m.printed('cup',holder,'D03_cup','磁钢定位杯',-Z,wall=1.7,color='plastic')
    m.add('magnet',cyl((0,0,pole),Z,e['magnet_d'],e['magnet_h']),'index',
          0.53,'径向两极磁钢',role='magnet')
    m.add('rod',cyl((0,0,start),Z,rod,4.8-start),'brass',pi*(rod/2)**2*(4.8-start)*.0085,
          f'黄铜杆 Ø{rod:g}×{4.8-start:.2f}',role='shaft')
    m.add('pigtail_mass',cyl((0,0,base-1),Z,.01,.01),'wire',t['wire_g'],
          '随电机线质量，仅配重',role='weight',cg=(0,-26,-L),group=stationary)
