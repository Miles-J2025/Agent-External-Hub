"""Softbox rig. Photography uses a separate collection and no image files."""
from core import *

def aim(obj,at,up=(0,1,0)):
    z=(obj.location-V(at)).normalized()
    x=V(up).cross(z).normalized()
    y=z.cross(x)
    obj.rotation_euler=M((x,y,z)).transposed().to_euler()

def camera(name,eye,at,width,ortho=False,lens=69,up=(0,1,0)):
    c=bpy.data.cameras.new(name)
    c.lens=lens
    c.sensor_width=36
    c.clip_start=1
    c.clip_end=5000
    c.ortho_scale=width
    if ortho:c.type='ORTHO'
    obj=bpy.data.objects.new(name,c)
    collection('90  Studio | views').objects.link(obj)
    obj.location=V(at)+V(eye).normalized()*(width*lens/36)
    aim(obj,at,up)
    return obj

def light(name,pos,dim,watts,color,at=(0,0,0)):
    d=bpy.data.lights.new(name,'AREA')
    d.energy=watts
    d.shape='RECTANGLE'
    d.size,d.size_y=dim
    d.color=color
    obj=bpy.data.objects.new(name,d)
    collection('91  Studio | sources').objects.link(obj)
    obj.location=pos
    aim(obj,at)
    return obj

def setup(root):
    s=S
    s.render.engine='CYCLES'
    s.cycles.device='CPU'
    s.cycles.samples=24
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.038
    s.cycles.max_bounces=5
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    s.cycles.sample_clamp_indirect=6
    s.render.resolution_x=1920
    s.render.resolution_y=1600
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
    s.render.image_settings.compression=36
    s.render.film_transparent=False
    s.render.threads_mode='FIXED'
    s.render.threads=3
    s.render.filepath='//T20_'
    s.render.fps=24
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.05
    world=bpy.data.worlds.new('Soft grey studio')
    world.use_nodes=True
    world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.56,.62,.74,1)
    world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.48
    s.world=world
    light('Key | silk',(-154,188,238),(200,154),1370000,(1,.944,.884))
    light('Edge | tall strip',(214,88,96),(44,216),745000,(.79,.894,1))
    light('Fill | book',(-60,-195,132),(185,70),410000,(.86,.925,1))
    light('Rim | back left',(-178,155,-154),(72,200),1160000,(.835,.914,1))
    light('Bounce | reverse',(140,-68,-258),(176,228),1440000,(1,.935,.86))
    s.camera=camera('01 • Cover',( .45,-.48,1.0),(0,9,0),263,lens=74)
    camera('02 • Elevation',(0,0,1),(0,16,0),224,True)
    camera('03 • Rear',(-.48,.63,-1),(0,10,-8),276,lens=76)
    camera('04 • Back elevation',(0,0,-1),(0,16,0),224,True)
    camera('05 • Crown',(.16,1.,.36),(0,25,0),274,lens=88)
    camera('06 • Console',(.4,-.7,1),(0,-29,15),173,lens=85)
    camera('07 • Carrier',(.05,-.22,-1),(0,-1,4),218,lens=96)
    camera('08 • Case inside',(-.08,-.16,1),(0,-1,-8),222,lens=88)
    camera('09 • PCB rear',(0,0,-1),(0,1,0),184,True)
    camera('10 • PCB face',(0,0,1),(0,1,0),184,True)
    camera('11 • Exploded',(1,-.52,.53),(0,3,-32),463,True)
    camera('12 • Thumb',(-.61,-.52,1),(-49,15,20),114,lens=88)
    camera('13 • Macro',(-.4,.37,-1),(0,22,0),105,lens=92)
    camera('14 • Side',(1,0,0),(0,15,0),202,True)
    camera('15 • Pack',(.22,-.48,-1),(0,-18,-23),224,lens=71)
    for key,col in COLS.items():
        if key.startswith('9'):col.hide_select=True
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type!='VIEW_3D':continue
            space=a.spaces.active
            space.clip_start=.12
            space.clip_end=8000
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
            space.shading.show_cavity=True
            space.shading.cavity_type='WORLD'
            space.shading.curvature_ridge_factor=1.25
            space.shading.curvature_valley_factor=1.05
            r=space.region_3d
            r.view_distance=292
            r.view_location=(0,10,0)
            r.view_rotation=s.camera.rotation_euler.to_quaternion()
            r.view_perspective='ORTHO'
