"""SMA whip, switches and crown fittings of the June sample, U1 / U2 / U3."""
from core import *
from housing import front

def switch(parent,s,top):
    x=s*(83.1 if top else 69.4)
    y=59.46 if top else 53.7
    z=.0 if top else front(x,y)
    axis=V((s*.31,.95,.06) if top else (s*.105,.195,.976)).normalized()
    q=axisq(axis)
    origin=V((x,y,z))
    name=(('SA','SB') if top else ('SC','SD'))[s>0]
    def at(t):return origin+axis*t
    a=group('T.'+name,at(-3),parent,'35  Switches','A','U1 D4',delta=(s*8,21 if top else 7,10 if top else 17))
    box(name+' | body',a,at(-7.74),(6.9,11.25,10.9),'Red',.67,q)
    box(name+' | cage',a,at(-2.82),(7.1,11.42,1.45),'Zinc',.37,q)
    for i in (-1,0,1):
        offset=q @ V((0,3*i,0))
        box(name+f' | tab{i:+}',a,at(-14.1)+offset,(1.22,1.24,2.45),'Pad',.14,q)
        if i!=1 or not top:
            cyl(name+f' | tin{i:+}',a,at(-15.11)+offset,1.05,1.3,'Nickel',.35,16,q)
    cyl(name+' | collar',a,at(.61),3.11,6.59,'Nickel',.15,48,q)
    ring(name+' | gasket',a,at(.78),5.12,3.11,1.4,'Gate',.13,64,q)
    spin(name+' | nut',a,at(1.55),[(4.36,0),(4.48,.22),(4.33,1.7),(3.57,3.3),
            (3.12,3.62),(2.08,3.62),(2.,3.1),(2.,0)],'Nickel',56,q,loop=True)
    ring(name+' | mouth',a,at(5.),2.39,1.32,.51,'Deep',.09,40,q)
    l=joint(name+' | throw',at(4.45),a,'X',-19 if s>0 else 19,
            (-20,20),'U1 U3','Local X at the mouth, illustrative throw.')
    # Local basis aligns the lever length with the inclined socket axis.
    l.rotation_euler=q.to_euler()
    BASE[l.name]=M.Translation(at(4.45)) @ q.to_matrix().to_4x4()
    REST[l.name]=l.matrix_basis.copy()
    h=11.5 if top else 14.5
    cyl(name+' | neck',l,at(5.98),1.25,4.1,'Nickel',.15,32,q)
    rings=[(rect(0,0,w,t,r,5),z0) for z0,w,t,r in [(0,2.53,2.36,1.),(2,2.95,1.42,.48),(h-.46,5.42,1.28,.29),(h,5.21,1.16,.28)]]
    ob=loft(name+' | blade',l,rings,'Machined',.085,origin=(0,0,0))
    ob.location=(0,0,2.43)
    ob.rotation_euler=(0,0,0)
    tx=s*(80.7 if top else 65.6)
    ty=53.22 if top else 47.5
    label(name+' | relief',parent,(tx,ty,front(tx,ty)+.16),name,2.7,'Moulded',thick=.071)

def crown(f,b):
    c=group('T • crown',(0,59.1,4),f,'36  Deck & antenna','A','U1 U2 U3 D2',delta=(0,32,0))
    # Raised tongue on the front edge, extending over both top jacks.
    plate('T01.Deck flange',c,(0,55.03,17.6),116,10.62,1.95,4.87,'Edge',.34,10)
    plate('T02.Deck',c,(0,58.98,4.38),61.3,10.46,27.85,3.97,'Edge',.89,8)
    plate('T03.Saddle',c,(0,58.39,18.33),46.75,10.88,4.6,2.44,'Graphite',.81)
    label('T04.Mark',c,(0,58.15,20.68),'T20',6.65,'Moulded',thick=.13)
    for i in (-1,1):
        box(f'T05.Notch {i:+}',c,(i*10.15,50.58,18.13),(4.,1.,.74),'Deep',.22)
        cyl(f'T06.Blanking plug {i:+}',c,(i*47,59.23,.44),4.81,1.76,'Graphite',.32,48,'Y')
        screw(f'T07.Deck screw {i:+}',c,(i*6.8,56.25,-9.5),1.63,'-Z','Screw',length=5)
    # Outside mouths. The matching PCB sockets are separate on the daughterboard.
    t=group('T08.USB-C mouth',(18.75,64.32,1.08),c,grade='A',evidence='U3 D4')
    ring('T09.Trainer seat',c,(-21.45,64.36,.0),3.46,2.68,.77,'Graphite',.14,52,'Y')
    ring('T10.Trainer bush',c,(-21.45,64.75,0),2.69,1.87,.97,'Screw',.11,52,'Y')
    cyl('T11.Trainer bore',c,(-21.45,64.25,0),1.88,.19,'Deep',0,40,'Y')
    plate('T12.USB seat',t,(18.75,64.26,1.08),10.7,4.92,.26,2.31,'Gate',.058,9,'Y')
    outer=rect(0,0,9.27,3.52,1.71,10)
    inner=rect(0,0,8.53,2.88,1.38,10)
    lip=sheet('T13.USB shroud',t,outer,[inner],.66,-.66,'Nickel',.063,'Y',origin=(0,0,0))
    lip.location=(0,.1,0)
    plate('T14.USB tongue',t,(18.75,64.75,1.08),6.53,.81,.57,.26,'Delrin',.091,6,'Y')
    for i in range(12):
        box(f'T15.Contact {i:02}',t,(16+i*.5,65.05,1.16),(.21,.08,.31),'Contact',.03)
    for s in (-1,1):switch(f,s,False);switch(f,s,True)
    # RF connector and the detachable hinged rod, as worn at U1 11:22.
    cyl('T20.SMA boss',c,(0,64.23,7.42),5.15,1.87,'Graphite',.39,52,'Y')
    cyl('T21.SMA nut',c,(0,66.23,7.42),4.92,2.35,'Brass',.24,6,'Y')
    cyl('T22.SMA barrel',c,(0,68.98,7.42),3.24,4.5,'Brass',.18,48,'Y')
    for i in range(6):ring(f'T23.Thread {i}',c,(0,67.83+i*.55,7.42),3.52,3.18,.28,'Brass',.07,44,'Y')
    a=group('T24 • whip',(0,68.35,7.42),c,grade='A',evidence='U1 U2',delta=(0,21,0))
    spin('T25.Ferrule',a,(0,68.1,7.42),[(5,0),(5.26,.42),(5.26,6.48),(4.81,7.07),(4.55,7.35),
              (4.55,18.63),(4.24,19.11)],'Graphite',56,'Y')
    ribs('T26.Flutes',a,(0,71.74,7.42),5.24,5.4,57,.13,'Gate','Y')
    cyl('T27.Hinge',a,(0,90.25,7.42),4.85,9.36,'Gate',.38,48)
    cyl('T28.Pivot',a,(0,90.25,12.06),1.31,.41,'Steel',.13,28)
    j=joint('T29 | fold',(0,90.25,7.42),a,'Z',45,(0,90),'U1 U2','Positive rotation unfolds the rod toward +Y.')
    spin('T30.Whip tube',j,(0,90.25,7.42),[(.8,0),(4.44,.3),(4.58,1.92),(4.67,16.4),(4.46,16.85),
             (4.36,17.42),(4.58,18.12),(4.34,50.7),(4.18,51.1),(4.16,52.7),(4.41,53.1),(4.41,58.82),
             (4.28,60.12),(3.9,61.23),(3.15,62.38),(2.1,63.12),(.68,63.59)],'Graphite',56,'X')
    for i in range(2):
        ring(f'T31.Band {i}',j,(51.2+i*1.4,90.25,7.42),4.38,4.16,.32,'Gate',.062,52,'X')
    return c
