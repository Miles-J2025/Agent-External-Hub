"""Small unpowered fit checks. All coordinates in mm, Z up on the bed."""
from pathlib import Path
import argparse
import json
import math
import cadquery as cq
import trimesh
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def bolt_circle(pcd, phase=0.0):
    """Only use the four equally spaced holes common to both faces of M1."""
    return [(0.5*pcd*math.cos(math.radians(phase+a)),
             0.5*pcd*math.sin(math.radians(phase+a))) for a in (0, 90, 180, 270)]


def coupons(p):
    m, e, f = (p[k] for k in ('motor', 'encoder', 'print'))
    for i, side in enumerate(('rotor', 'stator')):
        # Distinguish A and B by one and two notches at +u.
        wp = cq.Workplane('XY').circle(m['diameter']/2).extrude(2.4)
        for y in ([0] if i == 0 else [-3, 3]):
            wp = wp.cut(cq.Workplane('XY').center(m['diameter']/2,y).circle(1.8).extrude(3))
        wp = wp.cut(cq.Workplane('XY').circle(6.6).extrude(3))
        coords = bolt_circle(m[side+'_pcd'], m[side+'_phase_deg'])
        wp = wp.cut(cq.Workplane('XY').pushPoints(coords).circle(m['screw_clearance']/2).extrude(3))
        yield 'G0%d_%s' % (i+1, side), wp.val()
    wp = cq.Workplane('XY').box(46,24,6,centered=(True,True,False)).edges('|Z').fillet(2)
    for y, ds in ((-5, f['hole_series']), (5, f['insert_series'])):
        for x, d in zip((-15,-5,5,15),ds,strict=True):
            wp = wp.cut(cq.Workplane('XY').center(x,y).circle(d/2).extrude(7))
    wp = wp.cut(cq.Workplane('XY').center(-23,-12).circle(5).extrude(7))
    yield 'G03_fits',wp.val()
    wp = cq.Workplane('XY').box(32,34,2.4,centered=(True,True,False)).edges('|Z').fillet(3)
    pts = [(i*e['pitch_u']/2,j*e['pitch_v']/2) for i in (-1,1) for j in (-1,1)]
    wp = wp.cut(cq.Workplane('XY').pushPoints(pts).circle(1.2).extrude(3))
    wp = wp.cut(cq.Workplane('XY').circle(4.4).extrude(3))
    yield 'G04_encoder',wp.val()


def save_mesh(shape, dest):
    assert shape.isValid() and len(shape.Solids()) == 1, dest
    dest.parent.mkdir(parents=True,exist_ok=True)
    shape.exportStl(str(dest), tolerance=0.035,angularTolerance=0.13, relative=False, parallel=False)
    mesh = trimesh.load_mesh(dest)
    assert mesh.is_volume and mesh.body_count == 1, dest
    err = abs(1-mesh.volume/shape.Volume())
    assert err < 0.003 and abs(mesh.bounds[0,2]) < 0.0001, (dest,err,mesh.bounds)
    return dict(name=dest.stem, size_mm=np.round(mesh.extents,3).tolist(),
                triangles=len(mesh.faces), volume_mm3=round(mesh.volume,2),
                volume_error_pct=round(100*err,4), watertight=bool(mesh.is_watertight),
                bodies=mesh.body_count)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--config',type=Path,default=ROOT/'cad/parameters.json')
    cli.add_argument('--out',type=Path,default=ROOT/'print/mesh/gauges')
    args = cli.parse_args()
    config = json.loads(args.config.read_text(encoding='utf8'))
    for name, shape in coupons(config):
        print(json.dumps(save_mesh(shape,args.out/(name+'.stl'))))
