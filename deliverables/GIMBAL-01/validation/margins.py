"""Mechanical stop witnesses, conservative lens clearance and fit limits."""
import json
from pathlib import Path
import argparse
import numpy as np
from sweep import ROOT,Cluster,distance,transform


def stops(s,mesh):
    geo=s['parameters']['mechanism']
    rad,d=geo['stop_radius'],geo['stop_d']
    alpha=np.degrees(2*np.arcsin(d/(2*rad)))
    out=[]
    for k,limit in geo['hard_deg'].items():
        soft=geo['soft_deg'][k]
        fixed,drive=[Cluster([next(i for i in s['items'] if i['name']==k+'_'+part)],mesh)
                     for part in ('fixed','drive')]
        for sign in (-1,1):
            dist=lambda a:distance(fixed,drive,transform(s['axes'][k],sign*a))[0]
            hard=float(dist(limit))
            over=float(dist(limit+.5))
            margin=float(dist(soft))
            assert over<=0.0001 and hard<.02 and margin>1.0,(k,hard,over,margin)
            out.append(dict(joint=k,limit_deg=sign*limit,at_stop_tess_gap_mm=round(hard,5),
                            penetration_detected_0p5deg_past=over<=0,soft_gap_mm=round(margin,4),
                            analytic_pin_gap_mm=round(2*rad*np.sin(np.deg2rad(limit+alpha-soft)/2)-d,4)))
    return out


def view(s,mesh):
    """Conservative bounding boxes in phone coordinates. All yaw values enveloped.
    Lower bound on unblocked cone about +Y from a pupil disk, no glass optics.
    """
    gear=s['parameters']['mechanism']
    ax=s['axes']
    phone=next(i for i in s['items'] if i['name']=='R_camera')
    # Use the base of the reserved bump as the foremost permissible obstruction plane.
    apex=np.array([phone['center'][0],phone['bounds'][1],phone['center'][2]])
    pupil=22.
    groups={}
    for k in 'HYPR':
        items=[i for i in s['items'] if i['group']==k and i['role'] not in ('phone','weight','reserve')]
        arr=np.array([i['bounds'] for i in items]).reshape(-1,2,3)
        names=[i['name'] for i in items]
        if k=='R':
            boxes=[]
            names=[]
            for i in items:
                key=i['name']
                triangles=mesh[key+'_v'][mesh[key+'_f']]
                triangles=triangles[triangles[:,:,1].max(axis=1)>apex[1]]
                if not len(triangles):continue
                boxes.append(np.stack([triangles.min(axis=1),triangles.max(axis=1)],axis=1))
                names.extend([key]*len(triangles))
            arr=np.vstack(boxes)
        if k=='H':
            # Every point in H stays within its radial cylinder as the handle turns.
            xy=np.array(ax['Y'][0][:2])
            r=np.linalg.norm(np.abs(arr[:,:,:2]-xy).max(axis=1),axis=1)
            arr[:,0,:2]=xy-r[:,None]
            arr[:,1,:2]=xy+r[:,None]
        if k!='R':
            blocks=[]
            labels=[]
            for name,box in zip(names,arr):
                size=box[1]-box[0]
                count=np.maximum(np.ceil(size/14).astype(int),1)
                pitch=size/count
                low=box[0]+np.indices(count).reshape(3,-1).T*pitch
                blocks.append(np.stack([low,low+pitch],axis=1))
                labels.extend([name]*len(low))
            arr=np.vstack(blocks)
            names=labels
        groups[k]=(names,arr.mean(axis=1),(arr[:,1,:]-arr[:,0,:])/2)
    out={}
    for label in ('home','framing','soft_deg','hard_deg'):
        bounds=gear[label] if label in gear else (dict(P=15,R=10) if label=='framing' else dict(P=0,R=0))
        worst=90.
        witness={}
        for r in range(-bounds['R'],bounds['R']+1):
            R=transform(ax['R'],-r)
            for p in range(-bounds['P'],bounds['P']+1):
                RP=R@transform(ax['P'],-p)
                for k,M in (('H',RP),('Y',RP),('P',R),('R',np.eye(4))):
                    if k=='R' and (r!=0 or p!=0):continue
                    names,c,h=groups[k]
                    C=c@M[:3,:3].T+M[:3,3]-apex
                    H=h@np.abs(M[:3,:3].T)
                    lo=np.maximum(abs(C)-H,0)
                    far=C[:,1]+H[:,1]
                    radial=np.maximum(np.hypot(lo[:,0],lo[:,2])-pupil,0)
                    deg=np.where(far>0,np.degrees(np.arctan2(radial,far)),90.)
                    idx=np.argmin(deg)
                    if deg[idx]<worst:
                        worst=float(deg[idx])
                        witness=dict(pitch=p,roll=r,item=names[idx])
        out[label]=dict(lower_bound_half_cone_deg=round(worst,3),bound_set_by=witness)
    return dict(method='R triangle boxes and <=14 mm cells of other AABBs, 1 degree R/P grid, all yaw by radial H envelope, rigid bodies only',
                origin_mm=apex.tolist(),pupil_radius_mm=pupil,limits=out)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir',type=Path,default=ROOT/'build')
    a=ap.parse_args()
    s=json.loads((a.dir/'scene.json').read_text(encoding='utf8'))
    mesh=dict(np.load(a.dir/'scene.npz'))
    result=dict(stops=stops(s,mesh),optics=view(s,mesh))
    print(result)
    (a.dir/'margins.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
