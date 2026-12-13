"""Read back the actual neutral geometry, check bolt mates and staged approach."""
import argparse
import csv
from pathlib import Path
import json
import re
from collections import defaultdict
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parents[1]
LATER={
    'before_adapter':{'R_tray','R_fixed','Y_deck','R_device','R_camera','P_right'},
    'clamp':set(), 'deck':set(), 'outer':set(), 'neck':set(), 'foot':set(),
    'floor':set(), 'side':set(), 'axle_before_phone':{'R_tray','R_device','R_camera'},
    'sensor_off':{'R_fixed'},'phone_off':{'R_device','R_camera'},'encoder':{'H_grip'},
    'pitch_before_beam':{'R_fixed','R_device','R_end_pad2','R_end_pad3','R_tray'}
}


def delayed(tool):
    name=tool['screw']
    if tool['stage']=='cap_off':
        # Encoder PCB is mounted to its removable cap on the bench.
        return {name[0]+'_'+s for s in (('fixed','stator','rotor','drive') if '_pcb_' in name
                                        else ('cap','encoder'))}
    return LATER[tool['stage']]


def mates(items,tools):
    screws=[i for i in items if i['role']=='screw']
    inserts=[i for i in items if i['role']=='insert']
    occupied=set()
    assert len(screws)==len(tools)
    for i in inserts+screws:
        bb=np.array(i['bounds']).reshape(2,3)
        i['mid']=bb.mean(0)
        i['box']=bb
    rows=[]
    for s in screws:
        bb=s['box']
        axis=np.argmax(bb[1]-bb[0])
        rd=[j for j in range(3) if j!=axis]
        t=next(t for t in tools if t['screw']==s['name'])
        assert set(t['remove_or_fit_later'])<=delayed(t),t
        thread=s['label'].split('×')[0]
        if re.match(r'^[RPY]_[ab]_bolt',s['name']):
            mate=s['name'][0]+('_rotor' if '_a_' in s['name'] else '_stator')
            item=next(i for i in items if i['name']==mate)
            b=np.array(item['bounds']).reshape(2,3)
            length=min(bb[1,axis],b[1,axis])-max(bb[0,axis],b[0,axis])
            assert 2.999<=length<=3.001,(mate,length)
        elif s['name']=='P_axle':
            mate='P_axle_nut'
            nut=next(i for i in items if i['name']==mate)
            b=np.array(nut['bounds']).reshape(2,3)
            length=min(bb[1,axis],b[1,axis])-max(bb[0,axis],b[0,axis])
            assert length>=4.99 and bb[0,axis]<b[0,axis]-1.
        else:
            hits=[]
            for ins in inserts:
                b=ins['box']
                if np.linalg.norm((ins['mid']-s['mid'])[rd])>.012: continue
                depth=min(bb[1,axis],b[1,axis])-max(bb[0,axis],b[0,axis])
                if depth>.005: hits.append((ins,depth))
            assert len(hits)==1,(s['name'],hits)
            ins,length=hits[0]
            mate=ins['name']
            assert mate not in occupied and ins['label'].split('×')[0]==thread
            occupied.add(mate)
            assert length>=float(thread[1:])*.94-.001,(s['name'],length)
        rows.append(dict(screw=s['name'],size=s['label'],mate=mate,nominal_engagement_mm=round(length,3),
                         stage=t['stage'],approach_d_mm=t['bit_envelope_mm'],length_mm=t['reach_mm'],
                         fit_after_tool=' / '.join(t['remove_or_fit_later'])))
    assert len(occupied)==len(inserts)
    return rows


def bores(scene,mesh):
    data=scene['parameters']['motor']
    rows=[]
    for key,(o,n) in scene['axes'].items():
        o,n=np.array(o),np.array(n)
        u=np.roll([1.,0.,0.],1) if key=='P' else np.array([1.,0.,0.])
        v=np.cross(n,u)
        for side,part,level in [('rotor','drive',2.45),('stator','fixed',-data['length']-2.45)]:
            code=key+'_'+part
            s=trimesh.Trimesh(mesh[code+'_v'],mesh[code+'_f'])
            dist=data[side+'_pcd']/2
            for i in range(4):
                a=np.radians(i*90+data[side+'_phase_deg'])
                center=o+n*level+dist*(u*np.cos(a)+v*np.sin(a))
                ang=np.arange(24)*np.pi/12
                rays=np.cos(ang[:,None])*u+np.sin(ang[:,None])*v
                pts,indices,_=s.ray.intersects_location(np.tile(center,(24,1)),rays,multiple_hits=False)
                diam=2*np.linalg.norm(pts-center,axis=1)
                assert len(indices)==24 and max(abs(diam-data['screw_clearance']))<.01,code
                rows.append(dict(plate=code,hole=i+1,pcd=dist*2,angle=round(float(np.degrees(a)),3),
                                 min_d=round(float(diam.min()),5),max_d=round(float(diam.max()),5)))
    return rows


def writecsv(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dir',type=Path,default=ROOT/'build')
    root=cli.parse_args().dir
    load=lambda f: json.loads((root/f).read_text(encoding='utf8'))
    scene=load('scene.json')
    mesh=dict(np.load(root/'scene.npz'))
    for i in scene['items']:
        if i['role']=='weight': continue
        pts=mesh[i['name']+'_v']
        i['bounds']=np.r_[pts.min(0),pts.max(0)]
    fit=mates(scene['items'],load('neutral.json')['tools'])
    writecsv(root/'fasteners.csv',fit)
    holes=bores(scene,mesh)
    writecsv(root/'holes.csv',holes)
    by_label=defaultdict(list)
    for i in scene['items']:
        if i['role'] in ('hardware','shaft','insert','magnet','screw'):
            by_label[i['label']].append(i['name'])
    writecsv(root/'hardware.csv',[dict(item=k,qty=len(names),where=' '.join(sorted(names)))
                                 for k,names in sorted(by_label.items())])
    print('mapped',len(fit),'screws;',sum(bool(t['fit_after_tool']) for t in fit),
          'require staging;',len(holes),'motor bores pass 24 radial probes each')


if __name__=='__main__':
    main()
