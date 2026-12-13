"""Build the complete machine. Run from any directory, without python -O."""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
import csv
import cadquery as cq
from kernel import ROOT, read, RGB
from gauges import coupons, save_mesh
from model import build
from check import static_check, bb
from loom import loom


def writejson(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')


def table(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def color(key):
    return cq.Color(*[int(RGB[key][i:i+2],16)/255 for i in (0,2,4)])


def export_scene(m,dest,step=True):
    scene=[]
    assembly=cq.Assembly(name='GIMBAL_01')
    mesh={}
    total=0
    data=dict(parameters=m.p,axes={k:[o.tolist(),n.tolist()] for k,(o,n) in m.axes.items()})
    for i in m.items:
        if i.role!='weight':
            if step:
                assembly.add(i.shape,name=i.name,color=color(i.color))
            # Full in-memory BRep tessellation; also includes the motion reserves.
            vs,fs=i.shape.tessellate(.045,.115)
            mesh[i.name+'_v']=np.array([v.toTuple() for v in vs],dtype=np.float64)
            mesh[i.name+'_f']=np.asarray(fs,dtype=np.int32)
            total+=len(fs)
        inertia=cq.Shape.matrixOfInertia(i.shape)
        scene.append(dict(name=i.name,group=i.group,label=i.label,color=RGB[i.color],
                          role=i.role,code=i.code,mass=i.mass,center=i.centre().tolist(),
                          bounds=bb(i.shape).tolist(),volume=i.shape.Volume(),
                          inertia_per_g=(np.asarray(inertia)/i.shape.Volume()).tolist()))
    harness=[]
    for line,solid in loom(m):
        uid='wire_'+line.key
        tint='wire' if line.joint else 'index'
        if step: assembly.add(solid,name=uid,color=color(tint))
        verts,faces=solid.tessellate(.045,.15)
        mesh[uid+'_v']=np.array([v.toTuple() for v in verts],dtype=np.float64)
        mesh[uid+'_f']=np.asarray(faces,dtype=np.int32)
        total+=len(faces)
        harness.append(dict(name=uid,role='corridor',group=line.group,joint=line.joint,
                            color=RGB[tint],label=line.key,code='',volume=solid.Volume(),
                            bounds=bb(solid).tolist(),center=list(solid.Center().toTuple())))
    data.update(items=scene,harness=harness,triangles=total)
    writejson(dest/'scene.json',data)
    np.savez(dest/'scene.npz',**mesh)
    print('scene',len(scene),'items',total,'triangles',flush=True)
    if step:
        out=dest/'GIMBAL-01.step'
        assembly.export(str(out),exportType='STEP',mode='default',write_pcurves=True)
        print('STEP saved, reading back',out.stat().st_size,flush=True)
        sh=cq.importers.importStep(str(out)).val()
        solids=sh.Solids()
        actual=sorted(q.Volume() for q in solids)
        expected=sorted([i.shape.Volume() for i in m.items if i.role!='weight']+[c['volume'] for c in harness])
        assert len(actual)==len(expected),(len(actual),len(expected))
        delta=max(abs(a-b) for a,b in zip(actual,expected))
        row=dict(filename=out.name,parts=len(expected),solids=len(solids),wire_corridors=len(harness),
                 valid=sh.isValid(),volume_mm3=sum(actual),max_sorted_delta_mm3=delta,
                 bounds_mm=bb(sh).tolist(),size_bytes=out.stat().st_size,
                 sha256=hashlib.sha256(out.read_bytes()).hexdigest())
        print(row)
        writejson(dest/'step.json',row)
        assert delta<.02 and row['valid']


def print_files(m,dest,mesh_path):
    rows=[]
    results=[]
    def add(name,s,kind,label,qty,support,minwall):
        r=save_mesh(s,mesh_path/kind/(name+'.stl'))
        results.append(r)
        rows.append(dict(part=name,description=label,qty=qty,category=kind,material='PETG',
                         layer_mm=0.2,perimeters=5,infill_pct=40,support=support,
                         nominal_web_mm=minwall,bed_mm=' x '.join(str(x) for x in r['size_mm'])))
        print(name,qty,r['size_mm'],r['triangles'],flush=True)
    for n,s in coupons(m.p):
        add(n,s,'gauges',{'G01':'转子试片','G02':'定子试片','G03':'配合孔','G04':'编码器试片'}[n[:3]],1,'off','')
    for n,(s,label,support,wall) in m.meshes.items():
        add(n,s,'measure_first',label,sum(i.code==n for i in m.items),support,wall)
    table(dest/'parts.csv',rows)
    writejson(dest/'mesh.json',results)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--config',type=Path,default=ROOT/'cad/parameters.json')
    cli.add_argument('--out',type=Path,default=ROOT/'build')
    cli.add_argument('--mesh',type=Path,default=ROOT/'print/mesh')
    cli.add_argument('--no-step',action='store_true')
    cli.add_argument('--no-static',action='store_true')
    cli.add_argument('--no-print',action='store_true')
    args=cli.parse_args()
    if not __debug__:
        raise RuntimeError('Assertions required')
    args.out.mkdir(parents=True,exist_ok=True)
    m=build(read(args.config),True)
    if not args.no_print:
        print_files(m,args.out,args.mesh)
    export_scene(m,args.out,not args.no_step)
    if not args.no_static:
        result=static_check(m)
        writejson(args.out/'neutral.json',result)
        assert not result['overlaps_mm3'] and not result['invalid']


if __name__=='__main__':
    main()
