"""Headless Blender rendering of the actual neutral CAD triangles.
blender -b -t 2 -P assembly/render.py -- assembly exploded motor
"""
import bpy
import json
import sys
import math
import numpy as np
from mathutils import Vector, Matrix
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'
db=json.loads((BUILD/'scene.json').read_text(encoding='utf8'))
mesh=dict(np.load(BUILD/'scene.npz'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft='--draft' in args
views=[k for k in args if not k.startswith('--')] or ['assembly','exploded','motor','rear']
O=np.asarray(db['axes']['Y'][0])


def offset(i,view):
    k,g,n=i['code'],i['group'],i['name']
    if view=='exploded':
        if n in ('R_stator','R_shaft','R_rotor','R_rod','R_cup','R_magnet'): return np.array((0,28,98))
        if n in ('Y_stator','Y_shaft','Y_rotor','Y_rod','Y_cup','Y_magnet'): return np.array((0,0,-95))
        if n.startswith('Y_tie3_'): return np.array((56,0,0))
        if n.startswith(('Y_tie1_','Y_tie2_')):return np.array((0,0,24))
        if n in ('P_stator','P_shaft','P_rotor','P_rod','P_cup','P_magnet'): return np.array((26,0,45))
        if g=='H':
            if n.startswith('H_foam') or i['role']=='battery': return np.array((100,0,-95))
            if k=='H03_door' or n.startswith('H_floor_b') or n.startswith('H_floor_w'):return np.array((0,0,-122))
            return np.array((0,0,-95))
        if g=='R':
            if i['role']=='phone' or n=='R_usb': return np.array((0,185,98))
            if n.startswith('R_jaw'):
                return np.array((0,130,98+np.sign(i['center'][2])*20))
            if k=='D01_drive' or n.startswith('R_a_'): return np.array((0,68,98))
            if i['role'] in ('motor','magnet','shaft') or k=='D03_cup': return np.array((0,28,98))
            return np.array((0,130,98))
        if g=='P':
            return np.array((18 if n.startswith('P_right') else -18 if n.startswith('P_left') else 0,
                             -8,98))
        if g=='Y':
            if n.startswith('P_') or k=='Y01_right': return np.array((56,0,0))
            if n.startswith('Y_main') or n=='Y_control': return np.array((-106,0,0))
            if k in ('Y02_left','Y03_retainer') or n.startswith('Y_bearing'):return np.array((-44,0,0))
            if k in ('Y05_L','Y06_R') or n.startswith(('Y_foot','Y_slide_')):return np.array((0,0,24))
    return np.zeros(3)


def motor_shift(n):
    if n.startswith('Y_cap_bolt'): return -101
    if n=='Y_cap' or n.startswith('Y_pcb_nut'): return -79
    if n.startswith(('Y_encoder','Y_shim','Y_pcb_bolt')): return -57
    if n in ('Y_cup','Y_magnet'): return -34
    if n.startswith('Y_b_bolt'): return -20
    if n=='Y_fixed' or n.startswith(('Y_cap_nut','H_neck_nut')): return -12
    if n in ('Y_stator','Y_rotor','Y_rod','Y_shaft'): return 7
    if n=='Y_drive' or n.startswith('Y_a_nut'): return 46
    if n.startswith('Y_a_bolt'): return 61
    return None


def setup(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=4 if draft else 14
    scene.render.dither_intensity=0
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=2
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    sizes={'assembly':(1400,1370),'exploded':(1500,1300),'motor':(1370,750),'rear':(1350,1200)}
    size=(850,720) if draft else sizes[name]
    scene.render.resolution_x,scene.render.resolution_y=size
    scene.render.filepath=str(BUILD/(name+('_draft' if draft else '')+'.png'))
    scene.world=bpy.data.worlds.new('Diffuse Studio')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.75,.83,.93,1)
    bg.inputs[1].default_value=.62
    # Camera background is independent of environment light.
    tree=scene.world.node_tree
    backdrop=tree.nodes.new('ShaderNodeBackground')
    backdrop.inputs[0].default_value=(.925,.95,.965,1)
    backdrop.inputs[1].default_value=1.
    path=tree.nodes.new('ShaderNodeLightPath')
    mix=tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    tree.links.new(bg.outputs[0],mix.inputs[1])
    tree.links.new(backdrop.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.get('World Output').inputs['Surface'])
    scene.view_settings.view_transform='Standard'
    return scene


def lin(k):
    return tuple((int(k[i:i+2],16)/255.)**2.2 for i in (0,2,4))+(1.,)


def material(cache,key,metal=0.,rough=.42):
    if key not in cache:
        m=bpy.data.materials.new(key)
        m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=lin(key)
        bs.inputs['Metallic'].default_value=metal
        bs.inputs['Roughness'].default_value=rough
        cache[key]=m
    return cache[key]


def light(center,pos,energy,size):
    lamp=bpy.data.lights.new('Softbox','AREA')
    lamp.shape='DISK'
    lamp.energy=energy
    lamp.size=size
    ob=bpy.data.objects.new('Softbox',lamp)
    bpy.context.collection.objects.link(ob)
    ob.location=Vector(center)+Vector(pos)
    ob.rotation_euler=(Vector(center)-ob.location).to_track_quat('-Z','Y').to_euler()


def image(name):
    scene=setup(name)
    colors={}
    points=[]
    for it in db['items']+db.get('harness',[]):
        uid,role=it['name'],it['role']
        if role in ('weight','reserve'): continue
        if role=='corridor' and name!='rear': continue
        delta=motor_shift(uid)
        if name=='motor' and delta is None: continue
        v=mesh[uid+'_v']+offset(it,name)
        if name=='motor':
            v-=O
            v[:,2]+=delta
            v=v[:,[2,1,0]]*[1,1,-1]
        v=v*.001
        f=mesh[uid+'_f']
        # Weld face seams, retaining full-resolution BRep tessellation.
        v,indices=np.unique(v.round(8),axis=0,return_inverse=True)
        f=indices.reshape(-1)[f]
        data=bpy.data.meshes.new(uid)
        data.from_pydata(v.tolist(),[],f.tolist())
        data.update()
        ob=bpy.data.objects.new(uid,data)
        scene.collection.objects.link(ob)
        metal=.68 if role in ('screw','insert','motor','magnet','shaft','bearing') else .08
        if uid=='R_camera': metal=.67
        data.materials.append(material(colors,it['color'],metal,.31 if metal>.5 else .43))
        if uid=='R_device':
            bevel=ob.modifiers.new('Edge glints','BEVEL')
            bevel.width=.00023
            bevel.segments=2
            bevel.limit_method='ANGLE'
            bevel.angle_limit=.85
        points.append(v)
    points=np.vstack(points)
    camera=bpy.data.cameras.new('Orthographic')
    camera.type='ORTHO'
    camera.clip_start=.01
    camera.clip_end=10
    cam=bpy.data.objects.new('Camera',camera)
    scene.collection.objects.link(cam)
    scene.camera=cam
    pos={'assembly':(.68,1.42,.60),'exploded':(.94,1.38,.88),
         'rear':(-.75,-1.5,.47),'motor':(.76,1.55,.68)}[name]
    direction=Vector(pos).normalized()
    quat=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=quat.to_euler()
    Q=np.array(quat.to_matrix())
    projected=points@Q
    lower,upper=projected.min(0),projected.max(0)
    middle=Q@((lower+upper)/2)
    cam.location=Vector(middle)+direction*1.7
    dx,dy,_=upper-lower
    W,H=scene.render.resolution_x,scene.render.resolution_y
    camera.ortho_scale=1.13*max(dx/W,dy/H)*max(W,H)
    light(middle,(.42,.39,.72),5.9,.57)
    light(middle,(-.57,.23,.21),4,.42)
    light(middle,(.08,-.47,.51),7.5,.45)
    if name=='rear':
        light(middle,(-.31,-.54,-.04),1.8,.52)
    # Equal neutral background in every view. The solids are not edited for exploded views.
    scene.render.film_transparent=False
    bpy.ops.render.render(write_still=True)
    print('Rendered',name,scene.render.filepath,flush=True)


for v in views: image(v)
