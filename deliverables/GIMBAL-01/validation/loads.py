"""Mass ledger, rigid-body inverse dynamics and electrical sizing.
Lengths mm, masses g in the CAD. Convert to SI before computing forces.
"""
from pathlib import Path
import numpy as np
import math
import itertools
import json
import argparse
import csv
import sys
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad'))
from routes import routes

CHAIN='YPR'
GRAV=9.80665
EYE=np.eye(3)
LIMITS=dict(Y=(.32,.55),P=(.38,1.0),R=(.40,1.35))  # rad/s, rad/s²
PARASITIC=dict(Y=.004,P=.003,R=.0025)  # N m; design allowances only


def shift(v):
    return EYE*np.dot(v,v)-np.outer(v,v)


def describe(scene,slices):
    # The STEP uses separate decorative keep-outs with zero mass.
    items=[]
    for entry in scene['items']:
        i=entry.copy()
        if i['code'] and slices: i['mass']=slices[i['code']]
        i['I']=np.array(i['inertia_per_g'])*i['mass']
        i['c']=np.array(i['center'])
        items.append(i)
    # Flexible wires: split at mid-length into the two supporting frames.
    # Charge the stock motor leads within the original motor mass. Route
    # densities represent additional sheathing, signal wires, bus and extensions.
    for line in routes(scene['parameters'],scene['axes']):
        delta=np.diff(line.xyz,axis=0)
        lens=np.linalg.norm(delta,axis=1)
        masses=lens*line.gram_m/1000.
        points=(line.xyz[:-1]+line.xyz[1:])*.5
        # Distribute every span by uniform line integration, including straight spans.
        c=np.average(points,axis=0,weights=masses)
        I=sum(w*(shift(r-c)+shift(d)/12) for w,r,d in zip(masses,points,delta))
        groups=[line.group,line.joint] if line.joint else [line.group]
        for k in groups:
            items.append(dict(group=k,name='loom_'+line.key+'_'+k,mass=sum(masses)/len(groups),
                              I=I/len(groups),c=c,role='wire',label='附加线束',code=''))
    return items


def combine(entries):
    mass=sum(i['mass'] for i in entries)
    c=sum(i['mass']*i['c'] for i in entries)/mass
    inertia=sum(i['I']+i['mass']*shift(i['c']-c) for i in entries)
    return mass,c,inertia


def groups(scene,items):
    return {k:combine([i for i in items if i['group']==k]) for k in 'HYPR'}


def ledger(scene,items):
    report={}
    for j,key in enumerate(CHAIN):
        included=[i for i in items if i['group'] in CHAIN[j:]]
        g,c,I=combine(included)
        o,n=map(np.array,scene['axes'][key])
        r=c-o
        offset=np.linalg.norm(np.cross(r,n))
        eff=float(n@(I+g*shift(r))@n)*1e-9
        report[key]=dict(moving_g=g,centre_mm=c.tolist(),from_axis_mm=r.tolist(),
                         static_ecc_mm=offset,I_kgm2=eff,
                         own_g=sum(i['mass'] for i in included if i['group']==key),
                         full_gravity_Nm=g*GRAV*offset*1e-6,
                         torque_at_5mm_Nm=g*GRAV*5e-6)
    return report


def inverse(scene,group,pitch,roll,rates,accels):
    """Forward propagation of rigid accelerations, then sum moments about each joint.
    At rest with zero velocities and one nonzero acceleration this gives a mass-matrix column.
    """
    J={}
    T=np.eye(3)
    t=np.zeros(3)
    prev=np.zeros(3)
    W=np.zeros_like(rates)
    alpha=W.copy()
    ao=W.copy()
    for j,(key,deg) in enumerate(zip(CHAIN,(0,pitch,roll))):
        g,c,I=group[key]
        o,n=map(np.array,scene['axes'][key])
        O=T@o*.001+t
        N=T@n
        d=O-prev
        ao=ao+np.cross(alpha,d)+np.cross(W,np.cross(W,d))
        alpha=alpha+accels[:,j,None]*N+rates[:,j,None]*np.cross(W,N)
        W=W+rates[:,j,None]*N
        T=Rotation.from_rotvec(np.deg2rad(deg)*N).as_matrix()@T
        t=O-T@o*.001
        prev=O
        C=T@c*.001+t
        inertia=T@I@T.T*1e-9
        A=ao+np.cross(alpha,C-O)+np.cross(W,np.cross(W,C-O))
        moment=alpha@inertia.T+np.cross(W,W@inertia.T)
        J[key]=(N,O,C,g*.001,A, moment)
    torques=[]
    grav=[]
    for j,key in enumerate(CHAIN):
        N,O=J[key][:2]
        tau=0
        cg=np.zeros(3)
        for k in CHAIN[j:]:
            _,_,C,kg,A,M=J[k]
            tau=tau+M+np.cross(C-O,kg*A)
            cg+=kg*(C-O)
        torques.append(tau@N)
        grav.append(np.linalg.norm(np.cross(N,cg))*GRAV)
    return np.stack(torques,axis=1),np.array(grav)


def motion(scene,items,base,step=5):
    rates=list(itertools.product(*[(-LIMITS[k][0],0,LIMITS[k][0]) for k in CHAIN]))
    accels=list(itertools.product(*[(-LIMITS[k][1],LIMITS[k][1]) for k in CHAIN]))
    rate,acc=map(np.array,zip(*itertools.product(rates,accels)))
    # Append three unit accelerations for the inertia matrix.
    rate=np.vstack([rate,np.zeros((3,3))])
    acc=np.vstack([acc,EYE])
    group=groups(scene,items)
    peak=np.zeros(3)
    worstgrav=peak.copy()
    maxinertia=peak.copy()
    angles={}
    for k,v in scene['parameters']['mechanism']['soft_deg'].items():
        angles[k]=sorted(set(range(-v,v+1,step))|{v,0})
    poses=list(itertools.product(angles['P'],angles['R']))
    asym=0
    for p,r in poses:
        tau,gravity=inverse(scene,group,p,r,rate,acc)
        M=tau[-3:]
        asym=max(asym,float(np.max(abs(M-M.T))))
        assert np.linalg.eigvalsh(M).min()>0 and asym<1e-10
        if p==r==0:
            assert all(abs(base[k]['I_kgm2']-M[i,i])<1e-10 for i,k in enumerate(CHAIN))
        peak=np.maximum(peak,np.abs(tau[:-3]).max(0))
        worstgrav=np.maximum(worstgrav,gravity)
        maxinertia=np.maximum(maxinertia,np.diag(M))
    for j,key in enumerate(CHAIN):
        b=base[key]
        # Use 0.5 mm post-trim allowance OR the nominal sweep maximum, whichever is larger.
        gmax=max(worstgrav[j],b['moving_g']*.5e-6*GRAV)
        need=gmax+peak[j]+PARASITIC[key]
        b.update(rate_rad_s=LIMITS[key][0],accel_rad_s2=LIMITS[key][1],
                 peak_dyn_Nm=peak[j],peak_g_Nm=worstgrav[j],budget_g_Nm=gmax,
                 friction_and_cable_Nm=PARASITIC[key],max_I_kgm2=maxinertia[j],
                 need_Nm=need,sf_at_Kt_008=.08*.36/need,
                 Kt_required_for_1p5_at_036=1.5*need/.36,
                 max_ecc_for_1p5_mm=(.08*.36/1.5-peak[j]-PARASITIC[key])*1e6/(b['moving_g']*GRAV))
    return dict(poses=len(poses),rate_accel_combinations=len(rate)-3,pitch=angles['P'],roll=angles['R'],
                max_matrix_asymmetry_kgm2=asym)


def structure(scene,base):
    a=scene['parameters']['mechanism']
    B=a['bridge_half']
    W=base['P']['moving_g']*GRAV*.001
    cg=base['P']['centre_mm'][0]
    xL,xR=-B-16.5,B+13+scene['parameters']['motor']['length']*.5
    reaction_R=W*(cg-xL)/(xR-xL)
    reaction_L=W-reaction_R
    # Conservative 2g design cases, E=0.9 GPa for printed PETG.
    E=900.
    output={'L_reaction_1g_N':reaction_L,'R_reaction_1g_N':reaction_R,
            'left_bearing_sf_C0_2g':380/(2*reaction_L),
            'yaw_axial_2g_N':base['Y']['moving_g']*GRAV*.002,
            'roll_overhang_2g_Nm':base['R']['moving_g']*GRAV*2e-6*
              abs(base['R']['centre_mm'][1]+scene['parameters']['motor']['length']*.5)}
    # Rectangular ligaments chosen from cross sections, no assumed contribution from infill.
    for name,length,width,depth,load,media in [
        ('bottom_L',a['yaw_x']+B+19,20.,12.,2*(reaction_L+1.5),'cantilever'),
        ('bottom_R',B+19+scene['parameters']['motor']['length']-a['yaw_x'],20.,12.,2*(reaction_R+2.2),'cantilever'),
        ('pitch_bridge',2*B,10.,26.,2*W,'simply_supported'),
        ('post_lateral',101.,32.,7.,2*reaction_L,'cantilever')]:
        I=width*depth**3/12
        factor=3 if media=='cantilever' else 48
        defl=load*length**3/(factor*E*I)
        stress=load*length*depth/(2*I*(1 if media=='cantilever' else 4))
        freq=math.sqrt((load/defl)*1000/(load/(2*GRAV)))/(2*math.pi)
        output[name]=dict(length_mm=length,width_mm=width,depth_mm=depth,load_N=load,
                          I_mm4=I,disp_mm=defl,stress_MPa=stress,f_Hz=freq)
    return output


def electrical(scene):
    bat=scene['parameters']['pack']
    result=[]
    for R in (5.6,11.2):
        for iq in (.18,.36):
            p=1.5*R*iq**2
            bus=3*p/.83+1.6
            result.append(dict(R_star_ohm=R,Iq_peak_A=iq,Irms_A=iq/np.sqrt(2),Pcu_W=p,
                               Uq_dc=R*iq,bus_W=bus,bus_A_10p5V=bus/10.5,
                               usable_min=bat['capacity_Ah']*11.1*.75/bus*60,
                               max_K_W_for_20K=20/p))
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir',type=Path,default=ROOT/'build')
    ap.add_argument('--estimate',action='store_true')
    ap.add_argument('--step',type=int,default=5)
    a=ap.parse_args()
    scene=json.loads((a.dir/'scene.json').read_text(encoding='utf8'))
    masses={}
    if not a.estimate:
        with (a.dir/'slice.csv').open(encoding='utf8') as f:
            masses={r['part']:float(r['model_g']) for r in csv.DictReader(f)}
    items=describe(scene,masses)
    base=ledger(scene,items)
    out=dict(mass_basis='sliced PETG without support' if masses else 'preliminary',
             total_g=sum(i['mass'] for i in items),printed_g=sum(i['mass'] for i in items if i['code']),
             group_g={k:float(g) for k,(g,c,I) in groups(scene,items).items()},axes=base)
    out['grid']=motion(scene,items,base,a.step)
    out['structure']=structure(scene,base)
    out['electric']=electrical(scene)
    with (a.dir/'mass.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['id','group','code','label','role','grams','x_mm','y_mm','z_mm','Ixx_gmm2','Iyy_gmm2','Izz_gmm2'])
        for i in items:
            w.writerow([i['name'],i['group'],i['code'],i['label'],i['role'],round(i['mass'],5),
                        *np.round(i['c'],4),*np.round(np.diag(i['I']),3)])
    (a.dir/'loads.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8',newline='\n')
    print(out['total_g'],out['group_g'])
    for k,b in base.items():
        print(k,np.round(b['from_axis_mm'],3),'I',round(b['I_kgm2'],6),
              'need mNm',round(b['need_Nm']*1000,2),'SF',round(b['sf_at_Kt_008'],2))


if __name__=='__main__':
    main()
