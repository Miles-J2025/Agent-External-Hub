"""Create the portable project with Blender in background mode."""
import argparse, sys, os
from pathlib import Path
sys.dont_write_bytecode=True
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src))
import core
core.clear()
from core import *
import housing, studio, gimbals, console, crown, rear

def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    target=args.out.resolve()
    target.mkdir(parents=True,exist_ok=True)
    palette()
    root=group('T20 • 2023-06',(0,0,0),None,'00  T20 | master','A','U D')
    f,b=housing.housing(root)
    for sign in (-1,1): gimbals.carriage(f,sign)
    console.fascia(f)
    console.display(f)
    console.encoder(f)
    crown.crown(f,b)
    rear.handle(b)
    rear.fittings(f,b)
    deck,cradle=rear.powerbay(b)
    dock=rear.io(b)
    rear.shoulders(b)
    studio.setup(root)
    for o in [p for p in PARTS.values() if p.type=='MESH' and not p.get('open_graphic')]:
        bm=bmesh.new()
        bm.from_mesh(o.data)
        problems=sum(1 for e in bm.edges if not e.is_manifold or not e.is_contiguous)
        if problems or bm.calc_volume(signed=True)<=0: print('CHECK',o.name,problems,bm.calc_volume(signed=True))
        bm.free()
    print('Objects',len(PARTS))
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'T20.blend'),compress=True)

run()
