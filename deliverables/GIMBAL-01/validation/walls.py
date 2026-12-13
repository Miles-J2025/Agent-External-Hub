"""STL wall screening by inward normal rays and inspection of the first layer.
This is not a continuous local-thickness proof. Coordinates are in print space.
"""
import argparse
import csv
from pathlib import Path
import json
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parents[1]


def screen(f,allow_support):
    s=trimesh.load_mesh(f)
    assert s.is_volume and s.body_count==1
    # Test every triangle centroid and a repeatable area-weighted surface sample.
    sample,which=trimesh.sample.sample_surface(s,850,seed=472)
    points=np.vstack((s.triangles_center,sample))
    normals=np.vstack((s.face_normals,s.face_normals[which]))
    ray=-normals
    dist=np.full(len(points),np.inf)
    for i in range(0,len(points),200):
        idx=slice(i,i+200)
        hits,ids,_=s.ray.intersects_location(points[idx]+.005*ray[idx],ray[idx],multiple_hits=False)
        if len(ids): dist[ids+i]=np.linalg.norm(hits-points[ids+i],axis=1)
    assert np.isfinite(dist).mean()>.98,f
    plane=(s.triangles[:,:,2].max(axis=1)<.001)
    area=float(s.area_faces[plane].sum())
    q=int(np.argmin(dist))
    # Unsupported roofs and bridges are reported, not automatically classified as safe.
    roof=(s.face_normals[:,2]<-.72)&~plane
    return dict(part=f.stem,probes=len(points),misses=int(np.isinf(dist).sum()),
                bed_face_mm2=round(area,2),support=allow_support,
                under_1p2=int((dist<1.199).sum()),p01_mm=round(float(np.quantile(dist,.01)),3),
                min_mm=round(float(dist[q]),3),where=np.round(points[q],3).tolist(),
                direction=np.round(ray[q],3).tolist(),downward_mm2=round(float(s.area_faces[roof].sum()),2))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir',type=Path,default=ROOT/'build')
    ap.add_argument('--mesh',type=Path,default=ROOT/'print/mesh')
    ap.add_argument('--only',nargs='*')
    a=ap.parse_args()
    with (a.dir/'parts.csv').open(encoding='utf8') as f:
        table={r['part']:r['support'] for r in csv.DictReader(f)}
    results=[]
    for stl in sorted(a.mesh.rglob('*.stl')):
        if a.only and stl.stem not in a.only:continue
        r=screen(stl,table[stl.stem])
        results.append(r)
        print(r['part'],r['min_mm'],r['p01_mm'],r['under_1p2'],r['bed_face_mm2'],r['downward_mm2'],flush=True)
    if not a.only:
        assert {r['part'] for r in results}==set(table)
        (a.dir/'walls.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf8',newline='\n')
