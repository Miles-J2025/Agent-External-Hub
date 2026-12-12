"""Render the saved file in an independent background process."""
import bpy, sys, argparse, time
from pathlib import Path

ap=argparse.ArgumentParser()
ap.add_argument('--views',default='1')
ap.add_argument('--width',default=1920,type=int)
ap.add_argument('--samples',default=24,type=int)
ap.add_argument('--out',type=Path,required=True)
ap.add_argument('--prefix',default='T20')
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
args.out.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
s.render.resolution_percentage=100
s.render.resolution_x=args.width
s.render.engine='CYCLES'
s.cycles.device='CPU'
s.cycles.samples=args.samples
s.cycles.use_denoising=True
s.render.threads_mode='FIXED'
s.render.threads=3
s.render.use_persistent_data=False
def show(i):
    s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name.startswith(f'{i:02} '))
    s.render.resolution_y=round(args.width*{1:.83,2:.86,3:.83,4:.86,5:.68,6:.59,7:.78,8:.77,9:.79,10:.79,11:.68,12:.77,13:.78,14:1.,15:.73}.get(i,.83))
    s.render.filepath=str(args.out.resolve()/f'{args.prefix}-{i:02}.png')
    print('T20 view',i,s.camera.name,flush=True)
    bpy.ops.render.render(write_still=True)
for index in args.views.split(','):show(int(index))
