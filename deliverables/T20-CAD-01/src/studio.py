"""Softbox rig. Photography uses a separate collection and no image files."""

from core import BOARDS, COLS, M, MATS, ROLES, S, V, bpy, collection, pi


def aim(obj, at, up=(0, 1, 0)):
    z = (obj.location - V(at)).normalized()
    x = V(up).cross(z).normalized()
    y = z.cross(x)
    obj.rotation_euler = M((x, y, z)).transposed().to_euler()


def camera(name, eye, at, width, ortho=False, lens=69, up=(0, 1, 0)):
    c = bpy.data.cameras.new(name)
    c.lens = lens
    c.sensor_width = 36
    c.clip_start = 1
    c.clip_end = 5000
    c.ortho_scale = width
    if ortho:
        c.type = "ORTHO"
    obj = bpy.data.objects.new(name, c)
    collection("90  Studio | views").objects.link(obj)
    obj.location = V(at) + V(eye).normalized() * (width * lens / 36)
    aim(obj, at, up)
    return obj


def light(name, pos, dim, watts, color, at=(0, 0, 0)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = watts
    d.shape = "RECTANGLE"
    d.size, d.size_y = dim
    d.color = color
    obj = bpy.data.objects.new(name, d)
    collection("91  Studio | sources").objects.link(obj)
    obj.location = pos
    aim(obj, at)
    return obj


def setup(root):
    s = S
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 24
    s.cycles.use_denoising = True
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.038
    s.cycles.max_bounces = 5
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 3
    s.cycles.sample_clamp_indirect = 6
    s.render.resolution_x = 1920
    s.render.resolution_y = 1600
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.color_depth = "8"
    s.render.image_settings.compression = 36
    s.render.film_transparent = False
    s.render.threads_mode = "FIXED"
    s.render.threads = 3
    s.render.use_stamp_filename = False
    s.render.filepath = "//T20_"
    s.render.fps = 24
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = 0.05
    world = bpy.data.worlds.new("Soft grey studio")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.56, 0.62, 0.74, 1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.48
    s.world = world
    light("Key | silk", (-154, 188, 238), (200, 154), 1370000, (1, 0.944, 0.884))
    light("Edge | tall strip", (214, 88, 96), (44, 216), 745000, (0.79, 0.894, 1))
    light("Fill | book", (-60, -195, 132), (185, 70), 410000, (0.86, 0.925, 1))
    light("Rim | back left", (-178, 155, -154), (72, 200), 1160000, (0.835, 0.914, 1))
    light("Bounce | reverse", (140, -68, -258), (176, 228), 1440000, (1, 0.935, 0.86))
    s.camera = camera("01 • Cover", (0.45, -0.48, 1.0), (0, 12, 0), 265, lens=74)
    camera("02 • Elevation", (0, 0, 1), (0, 18, 0), 224, True)
    camera("03 • Rear", (-0.48, 0.63, -1), (0, 11, -8), 277, lens=76)
    camera("04 • Back elevation", (0, 0, -1), (0, 18, 0), 224, True)
    camera("05 • Crown", (0.16, 1.0, 0.36), (0, 25, 0), 274, lens=88)
    camera("06 • Console", (0.4, -0.7, 1), (0, -29, 15), 173, lens=85)
    camera("07 • Carrier", (0.05, -0.22, -1), (0, 15, 4), 244, lens=96)
    camera("08 • Case inside", (-0.08, -0.16, 1), (0, -1, -8), 222, lens=88)
    camera("09 • PCB rear", (0, 0, -1), (0, 0, 0), 214, True)
    camera("10 • PCB face", (0, 0, 1), (0, 0, 0), 214, True)
    camera("11 • Exploded", (1, -0.35, 0.64), (0, 12, -140), 685, True)
    camera("12 • Thumb", (-0.61, -0.52, 1), (-49, 15, 20), 114, lens=88)
    camera("13 • Macro", (-0.4, -0.22, -1), (0, 22, 0), 105, lens=92)
    camera("14 • Side", (1, 0, 0), (0, 15, 0), 202, True)
    camera("15 • Pack", (0.22, -0.48, -1), (0, 10, -12), 279, lens=71)
    # Camera-only opal paper. Hiding the viewport mesh keeps Frame All useful.
    paper = bpy.data.meshes.new("Studio paper")
    paper.from_pydata(
        [(-1400, -1400, 0), (1400, -1400, 0), (1400, 1400, 0), (-1400, 1400, 0)], [], [(0, 1, 2, 3)]
    )
    paper.materials.append(MATS["Stage"])
    c = bpy.data.objects.new("Studio • paper", paper)
    collection("92  Studio | paper").objects.link(c)
    c.location.z = -55.69
    c.visible_shadow = False
    c.visible_glossy = False
    c.visible_diffuse = False
    c.visible_transmission = False
    c.hide_set(True)
    for key, col in COLS.items():
        if key.startswith("9"):
            col.hide_select = True
    camera("16 • Both halves", (0, 0, -1), (0, 15, 0), 436, True)
    camera("17 • Operations", (-0.34, -0.47, 1), (0, 28, 0), 283, lens=79)
    camera("18 • Logic side", (0, -0.21, 1), (0, 22, 8), 84, lens=93)
    for screen in bpy.data.screens:
        for a in screen.areas:
            for pane in a.spaces:
                if pane.type == "FILE_BROWSER" and pane.params:
                    # Clear the entire legacy directory field, including its unused tail.
                    pane.params.directory = b"//" + b"./" * 315
                    pane.params.directory = b"//"
            if a.type != "VIEW_3D":
                continue
            space = a.spaces.active
            space.clip_start = 0.12
            space.clip_end = 8000
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
            space.shading.cavity_type = "WORLD"
            space.shading.curvature_ridge_factor = 1.25
            space.shading.curvature_valley_factor = 1.05
            r = space.region_3d
            r.view_distance = 292
            r.view_location = (0, 10, 0)
            r.view_rotation = s.camera.rotation_euler.to_quaternion()
            r.view_perspective = "ORTHO"


def inspection_scenes():
    """Each presentation is a set of instances. The part data lives only once."""
    from motion import ATLAS

    def scene(name, w, h, view, t):
        sc = bpy.data.scenes.new(name)
        sc.world = S.world
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 0.001
        sc.unit_settings.length_unit = "MILLIMETERS"
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 24
        sc.cycles.use_denoising = True
        sc.render.threads_mode = "FIXED"
        sc.render.threads = 3
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        sc.render.resolution_percentage = 100
        sc.render.use_stamp_filename = False
        sc.render.filepath = "//T20_"
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        sc.view_settings.exposure = 0.05
        sc.collection.children.link(COLS["91  Studio | sources"])
        sc.camera = next(o for o in S.objects if o.type == "CAMERA" and o.name.startswith(f"{view:02} "))
        sc.collection.objects.link(sc.camera)
        sc.frame_start = sc.frame_end = t
        sc.frame_set(t)
        return sc

    def instance(sc, col, name, transform):
        obj = bpy.data.objects.new(name, None)
        obj.instance_type = "COLLECTION"
        obj.instance_collection = col
        obj.empty_display_type = "PLAIN_AXES"
        obj.empty_display_size = 1.3
        obj.matrix_world = transform
        sc.collection.objects.link(obj)

    sc = scene("02 | PCB • paired faces", 2048, 1600, 9, 1)
    cam = next(o for o in S.objects if o.type == "CAMERA" and o.name.startswith("10 "))
    sc.collection.objects.link(cam)
    sc.timeline_markers.new("Rear", frame=1).camera = sc.camera
    sc.timeline_markers.new("Pilot", frame=2).camera = cam
    sc.frame_end = 2
    for key, bd in BOARDS.items():
        col = COLS[ROLES[bd.g.name]]
        x, y = ATLAS[key]
        instance(sc, col, "Sheet | " + key, M.Translation(V((x, y, 0)) - V(bd.center)))
    bench = scene("03 | Service • open housings", 2560, 1228, 16, 119)
    for name, col in COLS.items():
        v = int(name[:2])
        if v in (0, 21, 24, 25, 27, 51) or v >= 90:
            continue
        rear = 20 <= v <= 29 or 46 <= v <= 49 or v == 52
        trans = (
            (M.Translation(V((-103, 0, 0))) @ M.Rotation(pi, 4, "Y") @ M.Translation(V((0, 0, 119))))
            if rear
            else M.Translation(V((103, 0, 0)))
        )
        instance(bench, col, "Bench | " + name, trans)
    # Link real assemblies so the animation can be scrubbed or rendered without
    # studio paper cutting through the retreating back shell.
    sequence = scene("04 | Motion • teardown", 2560, 1638, 11, 164)
    sequence.frame_start = 1
    sequence.frame_end = 168
    sequence.render.fps = 24
    for name, col in COLS.items():
        if int(name[:2]) < 90:
            sequence.collection.children.link(col)
    for marker in S.timeline_markers:
        sequence.timeline_markers.new(marker.name, frame=marker.frame)
    track = sequence.camera.copy()
    track.data = track.data.copy()
    track.name = "Motion | service overview"
    sequence.collection.objects.link(track)
    sequence.collection.objects.unlink(sequence.camera)
    sequence.camera = track
    finish = track.location.copy()
    for t, width, z in [
        (1, 355, 0),
        (24, 405, 0),
        (48, 355, 0),
        (76, 382, -29),
        (96, 420, -54),
        (119, 538, -99),
        (147, 640, -127),
        (164, 685, -140),
        (168, 685, -140),
    ]:
        target = V((0, 12 + (17 if t == 24 else 0), z))
        direction = (
            V((0.45, -0.36, 1))
            .normalized()
            .lerp((finish - V((0, 12, -140))).normalized(), min(1, max(0, (t - 36) / 83)))
        )
        track.location = target + direction.normalized() * 1250
        aim(track, target)
        track.keyframe_insert(data_path="rotation_euler", frame=t)
        track.data.ortho_scale = width
        track.keyframe_insert(data_path="location", frame=t)
        track.data.keyframe_insert(data_path="ortho_scale", frame=t)
    sequence.frame_set(164)
    S.frame_set(1)
    bpy.context.view_layer.update()
