"""Consecutive-axis reduction of the entire yaw x pitch x roll lattice.
Uses full BRep tessellations for rigid items, and explicit routing reservations.
FCL computes surface distances on triangle pairs. Neutral containment is tested
separately by Boolean volume on native solids in cad/check.py.
"""
import argparse
import itertools
import json
from pathlib import Path
import fcl
import numpy as np
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parents[1]
CHAIN='HYPR'


def transform(axis,deg):
    o,n=axis
    T=np.eye(4)
    T[:3,:3]=Rotation.from_rotvec(np.asarray(n)*np.deg2rad(deg)).as_matrix()
    T[:3,3]=o-T[:3,:3]@o
    return T


class Cluster:
    def __init__(self,items,mesh):
        self.names=[]
        self.stops=[]
        xyz=[]
        triangles=[]
        n=t=0
        for i in items:
            name=i['name']
            v=mesh[name+'_v']
            f=mesh[name+'_f']
            xyz.append(v)
            triangles.append(f+n)
            n+=len(v)
            t+=len(f)
            self.names.append(name)
            self.stops.append(t)
        self.v=np.vstack(xyz)
        self.f=np.vstack(triangles).astype(np.int32)
        obj=fcl.BVHModel()
        obj.beginModel(t,n)
        obj.addSubModel(self.v,self.f)
        obj.endModel()
        self.body=fcl.CollisionObject(obj)
        self.body.computeAABB() if hasattr(self.body,'computeAABB') else None

    def lookup(self,index):
        return self.names[int(np.searchsorted(self.stops,index,side='right'))] if index>=0 else '?'


def distance(a,b,T):
    b.body.setTransform(fcl.Transform(T[:3,:3].copy(),T[:3,3].copy()))
    out=fcl.DistanceResult()
    result=fcl.distance(a.body,b.body,fcl.DistanceRequest(enable_nearest_points=True),out)
    if result<=1e-7:
        cr=fcl.CollisionResult()
        fcl.collide(a.body,b.body,fcl.CollisionRequest(num_max_contacts=1,enable_contact=True),cr)
        if cr.contacts:
            q=cr.contacts[0]
            return float(result),a.lookup(q.b1),b.lookup(q.b2)
    return float(result),a.lookup(out.b1),b.lookup(out.b2)


def rigid_test(scene,mesh,step,mode='all'):
    geo=scene['parameters']['mechanism']
    limits=geo['hard_deg']
    angles={}
    for k,v in limits.items():
        angles[k]=sorted(set(range(-v,v+1,step))|{v,0,-v,geo['soft_deg'][k],-geo['soft_deg'][k]})
    mats={k:{a:transform(scene['axes'][k],a) for a in L} for k,L in angles.items()}
    entries=[i for i in scene['items'] if i['role']!='weight']
    if mode=='external':
        # Remove deliberate close fits only for the second, service-clearance report.
        entries=[i for i in entries if i['role'] not in ('motor','shaft','magnet','bearing')
                 and i['code'] not in ('D03_cup',) and not i['name'].endswith('_drive')]
    groups={g:Cluster([i for i in entries if i['group']==g],mesh) for g in CHAIN}
    total=int(np.prod([len(v) for v in angles.values()]))
    print('representative lattice',mode,total,flush=True)
    records=[]
    for x,y in itertools.combinations(CHAIN,2):
        a,b=groups[x],groups[y]
        a.body.setTransform(fcl.Transform())
        rel=CHAIN[CHAIN.index(x)+1:CHAIN.index(y)+1]
        record=dict(groups=x+y,axes=rel,method='FCL triangle BVH',evaluations=0,
                    poses_covered=total,touch=[],unexpected=0)
        # A yaw rotation never changes height. Reject entire H-P and H-R
        # subgrids at once if their Z intervals are separated for all inner poses.
        low=1e6
        if x=='H' and y!='Y':
            # Vertices attaining a support function lie on the convex hull.
            from scipy.spatial import ConvexHull
            hull=b.v[ConvexHull(b.v).vertices]
            for pose in itertools.product(*(angles[k] for k in rel[1:])):
                T=np.eye(4)
                for k,ang in zip(rel[1:],pose): T=T@mats[k][ang]
                low=min(low,float((hull@T[2,:3]+T[2,3]).min()))
                record['evaluations']+=1
            gap=low-a.v[:,2].max()
            if gap>0.1:
                record.update(method='separating Z planes',lower_bound_mm=round(float(gap),5))
                records.append(record)
                print(record,flush=True)
                continue
        best=best_soft=1e6
        for pose in itertools.product(*(angles[k] for k in rel)):
            T=np.eye(4)
            pos=dict(zip(rel,pose))
            for k,ang in pos.items(): T=T@mats[k][ang]
            d,i,j=distance(a,b,T)
            record['evaluations']+=1
            endpoint=len(rel)==1 and abs(pose[0])==limits[rel]
            if d<=1e-6:
                intended=endpoint and {i,j}=={rel+'_fixed',rel+'_drive'}
                if len(record['touch'])<10:
                    record['touch'].append(dict(angles=pos,pair=[i,j],stop=intended))
                if not intended:
                    record['unexpected']+=1
            if d<best:
                best=d
                record.update(min_mm=round(best,6),pose=pos,items=[i,j])
            if all(abs(v)<=geo['soft_deg'][k] for k,v in pos.items()) and d<best_soft:
                best_soft=d
                record.update(soft_mm=round(d,6),soft_pose=pos,soft_items=[i,j])
        print(record,flush=True)
        records.append(record)
    return dict(mode=mode,step=step,angles=angles,poses=total,groups=records)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dir',type=Path,default=ROOT/'build')
    cli.add_argument('--step',type=int,default=2)
    cli.add_argument('--modes',nargs='+',default=['all','external'])
    a=cli.parse_args()
    scene=json.loads((a.dir/'scene.json').read_text(encoding='utf8'))
    mesh=dict(np.load(a.dir/'scene.npz'))
    records=[rigid_test(scene,mesh,a.step,mode) for mode in a.modes]
    (a.dir/'sweep.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf8',newline='\n')
    assert not sum(r['unexpected'] for result in records for r in result['groups'])
