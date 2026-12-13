"""Create the neutral assembly and print-ready solids."""
from kernel import *
from cradle import cradle
from yoke import pitch, legs, base
from handle import handle
from clips import saddles


def build(p,verbose=False):
    m=Machine(p)
    for job in (cradle,pitch,legs,base,handle,saddles):
        if verbose: print('building',job.__name__,flush=True)
        if job==legs: feet=job(m)
        elif job==base: yaw=job(m,feet)
        elif job==handle: job(m,yaw)
        else: job(m)
    return m


if __name__=='__main__':
    result=build(read(),True)
    print(len(result.items),len(result.meshes),len(result.tools))
    for name,(s,*_) in result.meshes.items():
        bb=s.BoundingBox()
        print(name,round(s.Volume()/1000,2),[round(d,2) for d in (bb.xlen,bb.ylen,bb.zlen)])
