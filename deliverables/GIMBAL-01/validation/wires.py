"""Sample constant-length service loops. Test line segments as round-ended capsules."""
from pathlib import Path
import sys
import json
import argparse
import itertools
import numpy as np
import fcl
from sweep import ROOT, CHAIN, Cluster, transform
sys.path.insert(0,str(ROOT/'cad'))
from routes import routes


def capsule(p,q,r):
    z=q-p
    l=np.linalg.norm(z)
    z/=l
    h=np.array([1.,0.,0.]) if abs(z[0])<.95 else np.array([0.,1.,0.])
    x=h-np.dot(h,z)*z
    x/=np.linalg.norm(x)
    R=np.array([x,np.cross(z,x),z]).T.copy()
    return fcl.CollisionObject(fcl.Capsule(r,l),fcl.Transform(R,(p+q)*.5))


def nearest(line,rad,g):
    record=(1e9,'?')
    for p,q in zip(line,line[1:]):
        probe=capsule(p,q,rad)
        out=fcl.DistanceResult()
        d=fcl.distance(g.body,probe,fcl.DistanceRequest(),out)
        if d<record[0]:
            record=(float(d),g.lookup(out.b1))
            if d<=0: break
    return record


def intervals(items):
    b=np.asarray([i['bounds'] for i in items])
    return b[:,:3],b[:,3:]


def transform_between(x,y,angles,lookup):
    # Transform a wire in group x into the coordinates of a solid in y.
    a,b=CHAIN.index(x),CHAIN.index(y)
    result=np.eye(4)
    for k in CHAIN[min(a,b)+1:max(a,b)+1]:
        result=result@lookup[k][angles[k]]
    return np.linalg.inv(result) if a<b else result


def run(scene,mesh,step):
    sets={k:[i for i in scene['items'] if i['group']==k and i['role']!='weight'] for k in CHAIN}
    bounds={k:intervals(s) for k,s in sets.items()}
    solids={k:Cluster(s,mesh) for k,s in sets.items()}
    axes,p=scene['axes'],scene['parameters']
    hard=p['mechanism']['hard_deg']
    vals={k:sorted(set(range(-v,v+1,step))|{v,0,-v,p['mechanism']['soft_deg'][k],
                                            -p['mechanism']['soft_deg'][k]}) for k,v in hard.items()}
    lookup={k:{v:transform(axes[k],v) for v in V} for k,V in vals.items()}
    static=list(routes(p,axes))
    dyn={(r.joint,0):r for r in static if r.joint}
    for k,V in vals.items():
        for v in V:
            if v:
                dyn[k,v]=next(r for r in routes(p,axes,{k:v}) if r.joint==k)
    result=[]
    # ±0.1 mm numerical allowance for small chord error on sampled curves.
    for r in static:
        inst=[dyn[r.joint,a] for a in vals[r.joint]] if r.joint else [r]
        info=dict(name=r.key,group=r.group,joint=r.joint,radius=r.radius,
                  length_mm=round(r.length(),3),min_bend_mm=round(min(x.bend() for x in inst),2),
                  variation_mm=round(max(x.length() for x in inst)-min(x.length() for x in inst),4),
                  tests=0,near_field=0,fail=0,closest_mm=1.e6)
        for k in CHAIN:
            a,b=CHAIN.index(r.group),CHAIN.index(k)
            relative=CHAIN[min(a,b)+1:max(a,b)+1]
            if r.joint and r.joint not in relative: relative+=r.joint
            low,high=bounds[k]
            # The entire yaw turn changes neither height nor the separation along Z.
            if 'Y' in relative and k!='H' and r.group=='H':
                zmax=max(x.xyz[:,2].max() for x in inst)+r.radius+.1
                if k in 'PR':
                    # Over-bound the pitch sweep by its largest radial distance in YZ.
                    # For R test the roll-dependent support at each inner angle.
                    v=solids[k].v
                    o=np.array(axes['P'][0])
                    from scipy.spatial import ConvexHull
                    hull=v[ConvexHull(v).vertices]
                    radius=0.
                    for u in (vals['R'] if k=='R' else [0]):
                        T=lookup['R'][u]
                        q=hull@T[:3,:3].T+T[:3,3]-o
                        radius=max(radius,float(np.linalg.norm(q[:,1:],axis=1).max()))
                    if o[2]-radius-zmax>10: continue
            if k=='H' and a>=2:
                # A cylinder around pitch encloses the samples at every pitch and yaw.
                o=np.array(axes['P'][0])
                if a==2:
                    radius=max(float(np.linalg.norm((x.xyz-o)[:,1:],axis=1).max()) for x in inst)
                else:
                    radius=max(float(np.linalg.norm(r.xyz-np.array(axes['R'][0]),axis=1).max())+
                               np.linalg.norm(o[1:]) ,0.)
                if o[2]-radius-r.radius-.1>high[:,2].max()+10: continue
            if k=='H' and a==1 and min(x.xyz[:,2].min() for x in inst)-r.radius-.1>high[:,2].max()+10:
                continue
            for ang in itertools.product(*(vals[j] for j in relative)):
                A=dict(zip(relative,ang))
                path=dyn[r.joint,A[r.joint]] if r.joint else r
                tr=transform_between(r.group,k,A,lookup)
                line=path.xyz@tr[:3,:3].T+tr[:3,3]
                # Reject whole per-component boxes before touching individual segments.
                lower=np.maximum(np.maximum(low-line.max(0),line.min(0)-high),0.)
                gap=np.sqrt((lower*lower).sum(1).min())-r.radius-.1
                info['tests']+=1
                if gap>=min(10.,info['closest_mm']): continue
                info['near_field']+=1
                d,item=nearest(line,r.radius+.1,solids[k])
                if d<=0: info['fail']+=1
                if d<info['closest_mm']:
                    info.update(closest_mm=round(d,5),nearest=item,angles=A)
        if info['closest_mm']>=10: info.update(closest_mm=10.,nearest='at least 10')
        result.append(info)
        print(info,flush=True)
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir',type=Path,default=ROOT/'build')
    ap.add_argument('--step',type=int,default=2)
    args=ap.parse_args()
    scene=json.loads((args.dir/'scene.json').read_text(encoding='utf8'))
    mesh=dict(np.load(args.dir/'scene.npz'))
    records=run(scene,mesh,args.step)
    (args.dir/'wires.json').write_text(json.dumps(dict(step=args.step,lines=records),indent=2)+'\n',
                                      encoding='utf8',newline='\n')
    assert not sum(s['fail'] for s in records)
