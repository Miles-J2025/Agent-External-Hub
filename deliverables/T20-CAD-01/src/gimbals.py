"""First-series black gimbals, seen from the pilot's seat.
D1 / D4 show white links and two adjacent brake leaves at pilot right.
Sensor type and hidden cams remain unassigned.
"""
from core import *
from housing import GX,GY

def sector(name,parent,center,r,h,angle,width,mat,inner=False):
    # Thin moving guards, developed along an arc, with real stick windows.
    x,y,z=center
    Y=r*radians(angle)
    outline=rect(0,0,width,Y*2,1.95)
    holes=[circ(0,0,2.8,32)] if inner else [rect(0,0,24.3,7.9,.55)]
    obj=sheet(name,parent,outline,holes,r,r-h,mat,.085,step=1.55,origin=(0,0,0),smooth=True)
    for v in obj.data.vertices:
        a,b,rad=v.co
        if inner:v.co=(rad*sin(b/r),a,rad*cos(b/r))
        else:v.co=(a,rad*sin(b/r),rad*cos(b/r))
    if inner:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm,faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
    obj.location=(BASE[parent.name].inverted() @ V(center))
    obj.data.update()
    BASE[name]=M.Translation(V(center))
    REST[name]=obj.matrix_basis.copy()
    return obj

def crown(g,p,x,y,z):
    pos=(x,y,z)
    spin(p+' | silver collet',g,pos,[(2.16,0),(2.36,.2),(2.36,3.35),(2.52,3.7),(2.52,4.75),(2.3,5),(2.3,5.25),
             (2.68,5.35),(2.68,8.5),(3.04,9.4),(3.15,10.7),(3.05,10.86),(1.72,10.86),(1.68,9.58),(1.1,9.55),(1.1,0)],'Machined',64,loop=True)
    ribs(p+' | lower flute',g,(x,y,z+2),2.4,2.9,28,.12,'Aluminum')
    ribs(p+' | knurl',g,(x,y,z+7),2.7,2.93,34,.14,'Machined')
    ring(p+' | lock collar',g,(x,y,z+5.1),2.55,1.8,.34,'Screw')
    ring(p+' | tip recess',g,(x,y,z+10.22),1.69,.87,.8,'Steel',.03,12)
    cyl(p+' | grub',g,(x,y,z+10),.91,.8,'Deep',.02,6)
    vs=[];fs=[]
    for j in range(12):
        phi=j*tau/12
        k=len(vs)
        for rr,a,h in [(1.84,-.222,10.72),(3.13,-.222,10.72),(3.13,.222,10.72),(1.84,.222,10.72),
                       (2.48,-.044,12.16),(2.85,-.044,12.33),(2.85,.044,12.33),(2.48,.044,12.16)]:
            vs.append((x+rr*cos(phi+a),y+rr*sin(phi+a),z+h))
        add_ring(fs,k,k+4,4)
        fs.extend([(k+3,k+2,k+1,k),(k+4,k+5,k+6,k+7)])
    mesh(p+' | twelve-point crown',g,vs,fs,'Nickel',pos,.045)

def carriage(root,s):
    x=s*GX
    y=GY
    z=1.6
    p='GR' if s>0 else 'GL'
    g=group(p+' • cassette',(x,y,z),root,'31  Gimbal | '+('right' if s>0 else 'left'),'A','U1 D1 D4',
            (s*47,0,-36),note='June black frame. Parting pitch and hidden pivot dimensions estimated.')
    square=rect(x,y,53.8,52.8,3.5,8)
    holes=[rect(x,y,42.9,43.4,6.2,8)]+[circ(x+dx,y+dy,1.24,22) for dx in (-24,24) for dy in (-23.1,23.1)]
    sheet(p+'.01 | keeper',g,square,holes,12.35,9.8,'Gate',.22)
    # A circular face plate with faceted window and an inboard access scallop.
    window=path([(-13.8,-16.4),(13.8,-16.4),(18.8,-10.3),(18.8,10.3),(13.8,16.4),(-13.8,16.4),(-18.8,10.3),(-18.8,-10.3)])
    access=x-s*22.08
    sheet(p+'.02 | mask',g,circ(x,y,26.49,104),[[(x+dx,y+dy) for dx,dy in window],circ(access,y,1.82,32)],14.,12.35,'Delrin',.185)
    ring(p+'.03 | witness lip',g,(x,y,14.1),24.31,23.59,.45,'Gate',.105,96)
    ring(p+'.04 | adjustment port',g,(access,y,14.27),3.17,1.9,.7,'Gate',.1)
    cyl(p+'.05 | recess',g,(access,y,11.85),1.8,.62,'Deep')
    screw(p+'.06 | cam screw',g,(access,y,12.18),1.22,mat='Screw')
    for i in (-1,1):
        a=p+('.A' if i==1 else '.B')
        xx=x+i*24.
        # cassette pylons, axle, and the separate bearing lids
        box(a+' | standard',g,(xx,y,1.0),(4.9,35.2,17.8),'Gate',.8)
        box(a+' | cap',g,(xx,y,-8.9),(5.1,20.,2.85),'Delrin',.45)
        cyl(a+' | bearing',g,(xx,y,z),4.7,6.4,'Graphite',.13,36,'X')
        cyl(a+' | bushing',g,(xx,y,z),3.0,7.2,'Steel',.17,36,'X')
        cyl(a+' | axle',g,(x+i*19.2,y,z),1.78,15,'Screw',.1,32,'X')
        for j in (-1,1):
            b=a+('n' if j>0 else 's')
            yy=y+j*23.1
            ring(b+'.mount',g,(xx,yy,5.2),2.75,1.22,9.35,'Graphite')
            screw(b+'.stud',g,(xx,yy,.5),1.82,'-Z','Screw',length=9)
            screw(b+'.cap',g,(xx,y+j*7.4,-10.36),1.54,'-Z','Zinc')
            box(b+'.tie',g,(x+i*18.,y+j*19.65,6.1),(9.4,3.6,8.1),'Gate',.51)
        box(a+' | upper rail',g,(x,y+i*19.72,5.1),(34.,4.4,9.9),'Gate',.57)
    pt=(x,y,z)
    pitch=joint(p+'.X | fore aft',pt,g,'X',-13 if s>0 else 16,(-21,21),'U1 D4','Right unit has friction leaves.')
    roll=joint(p+'.Y | across',pt,pitch,'Y',s*14,(-21,21),'U1 D4')
    sector(p+'.10 | drum',pitch,pt,15.24,1.46,76,30.5,'Graphite')
    sector(p+'.11 | inner shutter',roll,pt,12.94,1.17,75,7.2,'Gate',True)
    for k in range(-5,6):
        xx=x+2*k
        for j in (-1,1):
            a=.306*j
            length=.16 if k%5==0 else .088
            line(f'{p}.scale.{k:+}.{j:+}',pitch,[(xx,y+15.24*sin(a+j*b),z+15.24*cos(a+j*b)) for b in (0,length*.5,length)],.077,'Delrin',section=1)
    for i in (-1,1):
        a=p+('.C' if i>0 else '.D')
        box(a+'.yoke',pitch,(x+i*16.7,y,z),(2.68,27.6,12.9),'Gate',.69)
        box(a+'.yoke end',pitch,(x,y+i*12.3,z-1.7),(31,3.34,9.4),'Graphite',.49)
        box(a+'.lever',pitch,(x,y+i*11.6,-6.5),(24.6,3.15,2.3),'Delrin',.28)
        cyl(a+'.trunnion',pitch,(x,y+i*9.25,z),3.35,6.8,'Graphite',.12,28,'Y')
        for j in (-1,1):screw(a+f'.clamp{j:+}',pitch,(x+8*j,y+i*11.6,-7.68),1.28,'-Z','Zinc')
    cyl(p+'.12 | cross pin',roll,pt,1.76,20,'Steel',.12,32,'Y')
    cyl(p+'.13 | pivot',roll,pt,5.81,11.9,'Graphite',.42,48,'Y')
    spin(p+'.14 | stick',roll,pt,[(3.12,4.9),(3.22,5.2),(3.03,8.4),(2.25,9.7),(2.25,18.3),
            (1.86,19.2),(1.86,25.28),(1.5,25.44),(1.5,31.86)],'Steel',48)
    ring(p+'.15 | washer',roll,(x,y,18.94),2.65,2.27,.66,'Nickel')
    crown(roll,p,x,y,26.65)
    # rear mechanical linkages, distinct sprung and friction units
    link=group(p+'.20 | link set',(x,y,-9),g,grade='B',evidence='D4',note='Visible arms only. Spring and cams inferred, no dynamic simulation.')
    xx=x+s*20.25
    box(p+'.21 | return bar',link,(xx,y,-10.6),(2.82,30.,3.1),'POM',.65)
    box(p+'.22 | central rocker',pitch,(x,y+3.,-9.85),(26.,2.75,2.7),'POM',.38)
    for i in (-1,1):
        a=p+f'.23{i:+}'
        rod(a+'.foot',link,(xx,y+i*12,-10.2),(xx,y+i*14.7,-5.1),1.6,'POM')
        cyl(a+'.bush',link,(xx,y+i*14.6,-8.4),2.25,5.8,'Delrin')
        screw(a+'.pin',link,(xx,y+i*14.6,-11.3),1.24,'-Z','Zinc')
    if s>0:
        for i in range(2):
            q=x-20.3+4.3*i
            a=p+f'.brake{i+1}'
            # bent steel leaves
            outline=rect(q,y,3.95,37.2,1.6,6)
            def bend(X,Y):return -11.85-3.55*exp(-((Y-y)/9.2)**2)
            sheet(a+'.strip',link,outline,[circ(q,y+d,1.04,18) for d in (-16,16)],bend,lambda u,v:bend(u,v)-.53,
                  'Zinc',.055,smooth=True,step=1)
            for j in (-1,1):
                screw(a+f'.bolt{j:+}',link,(q,y+j*16,-12.57),1.56,'-Z','Nickel')
                cyl(a+f'.seat{j:+}',link,(q,y+j*16,-6.35),1.86,11.04,'Gate')
    else:
        box(p+'.24 | sprung bar',link,(x+18,y,-9.95),(3.1,26.2,3.4),'POM',.56)
        spring=[(x+17.8+.92*cos(k*.52),y-7+k*14/112,-11.15+.92*sin(k*.52)) for k in range(113)]
        line(p+'.25 | spring',link,spring,.155,'Steel',False,section=1)
    sensors=group(p+'.30 | sensor pair',(x,y,-5),g,grade='C',evidence='D4',note='Small sensing cards. IC and transfer principle unresolved. No RDC90 or Hall claim.')
    xx=x-s*27.55
    plate(p+'.31 | axis card',sensors,(xx,y,-1.5),11,21,1.1,1.4,'FR4',axis='X')
    box(p+'.32 | axis pickup',sensors,(xx-s*1.28,y,-1.5),(1.4,4.1,3.4),'IC',.14)
    box(p+'.33 | port',sensors,(xx-s*1.77,y-6,-2.25),(2.7,5.3,3.45),'Socket',.21)
    plate(p+'.34 | cross card',sensors,(x,y-s*14.45,-2.4),18,8.15,1.02,1.3,'FR4',axis='Y')
    box(p+'.35 | cross pickup',sensors,(x,y-s*13.3,-2.35),(4.1,1.2,3.4),'IC',.15)
    for i,mat in enumerate(['Red','POM','PVC']):
        line(p+f'.lead {i}',sensors,[(x-5*s+i*.52,y-s*15,-3),(x-9*s,y-s*16.2,-5.6-i*.5),
             (x-13*s,y-s*16.,-9-i*.55),(x-23*s,y-s*18.8,-11.3-i*.53),(xx,y-s*11,-7.4-i*.45),(xx-s*1.1,y-6+i,-3)],.265,mat)
    return g
