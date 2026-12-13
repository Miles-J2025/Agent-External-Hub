"""Adhesive cable-tie saddles, with a mechanical tie around the bundle."""
from kernel import *


def saddles(m):
    a=m.p['mechanism']
    B,L=a['bridge_half'],m.p['motor']['length']
    o=np.asarray(m.axes['Y'][0])
    py,pz=a['pitch_y'],a['pitch_z']
    h=pz-a['pivot_height']
    standard=[
        (o+[-51,-16,5],Y,-Z),
        ([-B+14,py+24,h+19],X,Y),
        ([B+5,py+24,h+19],X,Y),
        ([B+21+L,py+24,pz-54],Z,Y)]
    for j,(pos,u,n) in enumerate(standard):
        m.space('Y','Y_tie'+str(j)+'_',frame(pos,u,n))
        shell=box((0,0,6.2),(12,12,10.8))
        shell=shell.cut(hole((-6,0,12),X,8.8,12))
        shell=shell.cut(box((0,0,4),(4,14,2.4)))
        m.printed('saddle',shell,'C01_tie','直线束扎带座',X,wall=1.5,color='plastic')
        m.pad('tape',(0,0,.4),(11,11,.8),'扎带座泡棉胶 11×11×0.8')
    for j,x in enumerate((30,-36)):
        m.space('P','P_tie'+str(j)+'_',frame((x,-L-5,12.5),X,-Y))
        shell=box((0,8.75,5.2),(12,25.5,8.8))
        shell=shell.cut(hole((-6,15.5,10),X,8.4,12))
        # Tie passes across the overhanging flag, above the attachment area.
        shell=shell.cut(box((0,15.5,3.3),(4,13,2.3)))
        shell=shell.cut(box((0,6.5,2.8),(4,6,5)))
        m.printed('saddle',shell,'C02_flag','横梁高位扎带座',X,True,wall=1.3,color='plastic')
        m.pad('tape',(0,0,.4),(11,7.5,.8),'扎带座泡棉胶 11×7.5×0.8')
