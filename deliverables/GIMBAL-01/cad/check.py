"""Exact neutral-pose BRep interference, plus staged tool insertion tests."""
import itertools
import numpy as np
from kernel import *


def bb(s):
    b=s.BoundingBox()
    return np.array([b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax])


def common(s,t):
    ans=s.intersect(t,tol=1.e-7)
    return sum(abs(p.Volume()) for p in ans.Solids())


def static_check(m,tools=True):
    parts=[i for i in m.items if i.role!='weight']
    boxes=np.vstack([bb(i.shape) for i in parts])
    def candidates(b):
        return np.where((np.minimum(boxes[:,3:],b[3:])-np.maximum(boxes[:,:3],b[:3])>1e-5).all(axis=1))[0]
    n=0
    hits=[]
    invalid=[]
    for i,it in enumerate(parts):
        if not it.shape.isValid() or len(it.shape.Solids())!=1:
            invalid.append(it.name)
        for j in candidates(boxes[i]):
            if j<=i: continue
            ot=parts[j]
            n+=1
            v=common(it.shape,ot.shape)
            if v>1e-4:
                hits.append((it.name,ot.name,round(v,5)))
                print('overlap',*hits[-1],flush=True)
    print('neutral',len(parts),'solids,',n,'candidate pairs;',len(hits),'clashes;',invalid,'invalid')
    checks=[]
    if tools:
        for name,p,v,d,length,stage in m.tools:
            # Straight tool envelope beyond the screw head. Contacts with later parts reported.
            probe=cyl(p+.05*v,v,d+.25,length)
            blocked=[]
            for j in candidates(bb(probe)):
                ot=parts[j]
                if ot.name!=name and common(probe,ot.shape)>1.e-4:
                    blocked.append(ot.name)
            if blocked:
                print('tool',name,stage,blocked,flush=True)
            checks.append(dict(screw=name,stage=stage,bit_envelope_mm=round(d+.25,3),
                               reach_mm=length,remove_or_fit_later=blocked))
    return dict(method='OpenCASCADE BRep common; report solid volumes > 0.0001 mm3',
                items=len(parts),all_pairs=len(parts)*(len(parts)-1)//2,box_candidates=n,
                invalid=invalid,overlaps_mm3=hits,tools=checks)


if __name__=='__main__':
    from model import build
    m=build(read(),True)
    result=static_check(m)
    dest=ROOT/'build'
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'neutral.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    assert not result['invalid'] and not result['overlaps_mm3']
