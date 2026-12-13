"""First-moment sensitivity to assumed mass error; no hardware distribution is implied."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
VAR=('roll_x','roll_z','pitch_y','pitch_z','yaw_x','yaw_y')
LIMIT=((-5,5),(-1,1),(-6,6),(-2,2),(9,27),(-5,5))


def run(root,seed=4108,n=4096):
    data=json.loads((root/'scene.json').read_text(encoding='utf8'))
    with (root/'mass.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    rng=np.random.default_rng(seed)
    N=n+1
    def error(amp):
        a=rng.uniform(-amp,amp,N)
        a[0]=0.
        return a
    motor_err={k:error(.05) for k in 'RPY'}
    first=np.zeros((N,3,3))
    base=np.zeros((N,3))
    lever=np.zeros((N,6))
    for row in rows:
        key=row['id']
        g=row['group']
        role=row['role']
        if g=='H':continue
        mass=float(row['grams'])
        if role=='motor':dm=motor_err[key[0]]
        elif role in ('controller','sensor'):dm=error(.2)
        elif role in ('wire','weight'):dm=error(.3)
        elif role=='phone':dm=error(.05)
        elif role=='print':dm=error(.08)
        else:dm=error(.05)
        w=mass*(1+dm)
        c=np.array([float(row[k+'_mm']) for k in 'xyz'])
        coord=np.tile(c,(N,1))
        if key=='R_device':
            for j,span in enumerate((4.,1.,1.5)):coord[:,j]+=error(span)
        for j,k in enumerate('RPY'):
            if g not in 'RPY'[:j+1]:continue
            o=data['axes'][k][0]
            base[:,j]+=w
            first[:,j]+=w[:,None]*(coord-o)
        # Approximate carriers: ignore cable shape change when translating the sliders.
        if g=='R' and key.startswith(('R_tray','R_device','R_imu','R_end_pad','R_jaw','loom_imu_lead')):
            lever[:,0]+=w
        if key=='R_device' or (key.startswith('R_jaw') and not any(t in key for t in ('nut','bolt','washer'))):
            lever[:,1]+=w
        follows_R=(g=='R' or (g=='P' and (key.startswith(('R_','P_tie','loom_')) or
                     '_beam' in key or '_ws' in key and ('left' in key or 'right' in key))))
        if follows_R:
            lever[:,2:4]+=w[:,None]
        elif key in ('P_left','P_right'):
            lever[:,3]+=w
        on_yaw_drive=key.startswith(('Y_drive','Y_a_','Y_yaw_','Y_rotor','Y_cup','Y_magnet','Y_rod'))
        if not on_yaw_drive:
            lever[:,5]+=w
            if not key.startswith(('Y_deck','Y_slide_','Y_tie0_')):lever[:,4]+=w
    neutral=np.array([data['parameters']['mechanism'][k] for k in VAR])
    low,high=np.array(LIMIT).T
    settings=np.zeros((N,6))
    rel=[(0,2),(1,2),(0,1)]
    result={}
    all_ok=np.ones(N,dtype=bool)
    for j,k in enumerate('RPY'):
        ii=2*j
        axes=rel[j]
        before=np.linalg.norm(first[:,j,axes],axis=1)/base[:,j]
        required=neutral[ii:ii+2]+(1 if j else -1)*first[:,j,axes]/lever[:,ii:ii+2]
        settings[:,ii:ii+2]=np.clip(np.round(required/.2)*.2,low[ii:ii+2],high[ii:ii+2])
        delta=(settings[:,ii:ii+2]-neutral[ii:ii+2])*lever[:,ii:ii+2]
        first[:,j,axes]+=(1 if not j else -1)*delta
        if j==0:
            first[:,1,2]+=delta[:,1]
            first[:,2,0]+=delta[:,0]
        if j==1:
            first[:,2,1]-=delta[:,0]
        after=np.linalg.norm(first[:,j,axes],axis=1)/base[:,j]
        all_ok &= after<=.5
        result[k]=dict(lever_g=lever[0,ii:ii+2].tolist(),nominal_ideal_mm=required[0].tolist(),
              p95_before_mm=float(np.quantile(before[1:],.95)),
              p95_after_mm=float(np.quantile(after[1:],.95)),
              at_travel_limit=int(np.count_nonzero(np.any((required[1:]<low[ii:ii+2]) | (required[1:]>high[ii:ii+2]),axis=1))),
              worst_residual_mm=float(after[1:].max()))
    return dict(seed=seed,samples=n,increment_mm=.2,variables=VAR,intervals=LIMIT,
                all_below_0p5_mm=int(all_ok[1:].sum()),axes=result)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dir',type=Path,default=ROOT/'build')
    opt=cli.parse_args()
    out=run(opt.dir)
    print(json.dumps(out,ensure_ascii=False))
    (opt.dir/'trim.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8',newline='\n')
