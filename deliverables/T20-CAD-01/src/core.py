"""Geometry in millimetres. Local +Z faces the pilot. Blender 5.2 LTS."""

import bpy, bmesh
from math import pi, tau, sin, cos, atan2, radians, hypot
from mathutils import Vector as V, Matrix as M, Quaternion, geometry
from collections import defaultdict

S = bpy.context.scene
ROOTS = {}
BASE = {}
REST = {}
MATS = {}
COLS = {}
PARTS = {}
ROUTES = {}
JOINTS = {}
BOARDS = {}
ROLES = {}
KEYS = {}
MODEL = None


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global S
    S = bpy.context.scene
    S.name = "01 | T20 • 2023.06"
    S.unit_settings.system = "METRIC"
    S.unit_settings.scale_length = 0.001
    S.unit_settings.length_unit = "MILLIMETERS"
    S.unit_settings.use_separate = False
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files = False


def collection(name):
    if name not in COLS:
        c = bpy.data.collections.new(name)
        S.collection.children.link(c)
        COLS[name] = c
    return COLS[name]


def linear(value):
    v = value / 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def rgb(color):
    return (*[linear(int(color[k : k + 2], 16)) for k in (0, 2, 4)], 1)


def material(name, hex, rough=0.44, metal=0, grain=0, emission=0, coat=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = rgb(hex)
    m.metallic = metal
    m.roughness = rough
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    p = nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = m.diffuse_color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.17
    if name in ("Glass", "Marine ABS", "Graphite", "Edge", "Piano", "IC", "FR4"):
        p.inputs["Specular IOR Level"].default_value = {
            "Glass": 0.09,
            "Marine ABS": 0.32,
            "Graphite": 0.355,
            "Piano": 0.34,
            "IC": 0.195,
            "FR4": 0.202,
        }.get(name, 0.345)
    if emission:
        p.inputs["Emission Color"].default_value = m.diffuse_color
        p.inputs["Emission Strength"].default_value = emission
    if grain:
        uv = nodes.new("ShaderNodeTexCoord")
        uv.location = (-880, 0)
        tex = nodes.new("ShaderNodeTexNoise")
        tex.location = (-650, 0)
        tex.inputs["Scale"].default_value = grain
        tex.inputs["Detail"].default_value = 2.4
        tex.inputs["Roughness"].default_value = 0.58
        links.new(uv.outputs["Object"], tex.inputs["Vector"])
        b = nodes.new("ShaderNodeBump")
        b.location = (-315, 0)
        b.inputs["Strength"].default_value = 0.23
        b.inputs["Distance"].default_value = 0.025 if grain > 5 else 0.05
        links.new(tex.outputs["Fac"], b.inputs["Height"])
        links.new(b.outputs["Normal"], p.inputs["Normal"])
    MATS[name] = m
    return m


def palette():
    for args in [
        ("Marine ABS", "303643", 0.466, 0.075, 7, 0, 0.048),
        ("Raised ABS", "414B58", 0.395, 0.12, 7),
        ("Edge", "222B37", 0.42, 0.05, 7),
        ("Overmould", "23262C", 0.64, 0, 3.2),
        ("Graphite", "21242A", 0.415, 0.06, 8),
        ("Piano", "17181C", 0.21, 0.12, 0, 0, 0.36),
        ("Piano edge", "282A2F", 0.26, 0.14, 0, 0, 0.32),
        ("Gate", "121418", 0.385, 0.02, 7.5),
        ("Delrin", "313339", 0.365, 0.04, 5),
        ("Deep", "07090D", 0.56),
        ("Glass", "0E1425", 0.185, 0.02, 0, 0, 0.045),
        ("Pixel", "D8EEFF", 0.26, 0, 0, 1.45),
        ("Pilot", "21FF45", 0.26, 0.06, 0, 1.37),
        ("Smoke", "565B65", 0.36, 0.22, 0, 0, 0.27),
        ("Key", "30323A", 0.38, 0, 3),
        ("Ink", "E5E4DE", 0.41),
        ("Moulded", "19202A", 0.43),
        ("Soft ink", "B2B7BF", 0.46),
        ("Aluminum", "C9CED1", 0.29, 0.82, 10),
        ("Nickel", "D8D8D6", 0.225, 0.92),
        ("Steel", "88939D", 0.325, 0.82),
        ("Screw", "575D64", 0.32, 0.76),
        ("Zinc", "ABA79B", 0.32, 0.76),
        ("Machined", "E9E6DD", 0.265, 0.84),
        ("Brass", "CF9947", 0.29, 0.8),
        ("Contact", "E0B269", 0.3, 0.69),
        ("Ceramic", "F4ECE2", 0.43),
        ("POM", "DADBD4", 0.38),
        ("FR4", "086640", 0.415, 0.025, 7, 0, 0.032),
        ("Mask relief", "135D3C", 0.336, 0.134, 6),
        ("Via", "153A29", 0.48, 0.05),
        ("FR4 edge", "8D946A", 0.49),
        ("Silk", "DFE7D7", 0.45),
        ("Pad", "C0BBB1", 0.365, 0.67),
        ("IC", "202126", 0.49, 0.025, 10),
        ("Mica", "AA875D", 0.43),
        ("Ferrite", "696971", 0.49),
        ("Socket", "E6DDC6", 0.42),
        ("Red", "BF292A", 0.44),
        ("Sun", "F9AE24", 0.36),
        ("Polyimide", "BA7321", 0.32, 0.12),
        ("Tape", "F1EEE9", 0.48, 0, 5),
        ("Aqua", "439AA6", 0.41),
        ("PVC", "202126", 0.4),
        ("Cell", "A8D581", 0.4, 0.13),
        ("Foam", "3E4045", 0.74, 0, 3),
        ("Stage", "BCC5CF", 0.66),
        ("Shadow", "202938", 0.75),
    ]:
        material(*args)


def axisq(axis):
    if isinstance(axis, Quaternion):
        return axis
    if isinstance(axis, str):
        if axis == "Z":
            return Quaternion()
        if axis == "-Z":
            return Quaternion((0, 1, 0), pi)
        if axis == "Y":
            return Quaternion((1, 0, 0), -pi / 2)
        if axis == "-Y":
            return Quaternion((1, 0, 0), pi / 2)
        if axis == "X":
            return Quaternion((0, 1, 0), pi / 2)
        if axis == "-X":
            return Quaternion((0, 1, 0), -pi / 2)
    return V((0, 0, 1)).rotation_difference(V(axis).normalized())


def create(name, data, parent, world, axis="Z", col=None):
    # World rest transforms are explicit. No context selection or hidden constraints.
    obj = bpy.data.objects.new(name, data)
    if obj.name != name:
        raise ValueError("duplicate or truncated name " + name)
    if parent is not None:
        obj.parent = parent
    c = collection(col) if col else COLS[ROLES[parent.name]]
    c.objects.link(obj)
    ROLES[name] = c.name
    mat = M.Translation(V(world)) @ axisq(axis).to_matrix().to_4x4()
    local = (BASE[parent.name].inverted() @ mat) if parent else mat
    obj.matrix_basis = local
    BASE[name] = mat
    REST[name] = local
    PARTS[name] = obj
    return obj


def group(
    name, pos=(0, 0, 0), parent=None, col=None, grade="B", evidence="", delta=None, axis="Z", note=""
):
    obj = create(name, None, parent, pos, axis, col)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 1.35
    obj["evidence_level"] = grade
    obj["source_id"] = evidence
    if note:
        obj["scope"] = note
    if delta:
        obj["separation_mm"] = list(map(float, delta))
        ROUTES[name] = tuple(delta)
    ROOTS[name] = obj
    return obj


def joint(name, pt, parent, axis, end, limit, source, desc="", grade="B"):
    obj = group(name, pt, parent, grade=grade, evidence=source, note=desc)
    obj.empty_display_type = "ARROWS"
    obj.empty_display_size = 2.5
    obj["axis"] = axis
    obj["preview_range"] = list(map(float, limit))
    obj["range_units"] = "mm" if axis.startswith("T") else "deg"
    JOINTS[name] = (axis, end, limit)
    return obj


def bevel(obj, w, segs=3):
    if w:
        m = obj.modifiers.new("Edge roll | mm", "BEVEL")
        m.width = w
        m.limit_method = "ANGLE"
        m.angle_limit = radians(33)
        m.segments = segs
        m.harden_normals = True
        m.use_clamp_overlap = True
        m.face_strength_mode = "FSTR_AFFECTED"
        n = obj.modifiers.new("Face weighted normals", "WEIGHTED_NORMAL")
        n.keep_sharp = True
        n.weight = 50
    return obj


def mesh(name, parent, vs, fs, mat, origin=None, edge=0, smooth=False, axis="Z", repair=False, sharp=None):
    if not vs or not fs:
        raise ValueError(name)
    if origin is None:
        origin = tuple((min(v[k] for v in vs) + max(v[k] for v in vs)) / 2 for k in range(3))
    o = V(origin)
    me = bpy.data.meshes.new(name)
    local = [V(v) - o for v in vs]
    me.from_pydata(local, [], fs)
    me.materials.append(MATS[mat])
    if repair or sharp is not None:
        bm = bmesh.new()
        bm.from_mesh(me)
        if repair:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if sharp is not None:
            bm.normal_update()
            for e in bm.edges:
                if e.calc_face_angle(0) > radians(sharp):
                    e.smooth = False
        bm.to_mesh(me)
        bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return bevel(create(name, me, parent, o, axis), edge)


def add_ring(fs, a, b, n, flip=False):
    for i in range(n):
        j = (i + 1) % n
        q = (a + i, a + j, b + j, b + i)
        fs.append(q[::-1] if flip else q)


def box(name, parent, p, size, mat, edge=0.1, axis="Z"):
    x, y, z = [v * 0.5 for v in size]
    vs = [
        V(p) + V(v)
        for v in (
            (-x, -y, -z),
            (x, -y, -z),
            (x, y, -z),
            (-x, y, -z),
            (-x, -y, z),
            (x, -y, z),
            (x, y, z),
            (-x, y, z),
        )
    ]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7)]
    add_ring(fs, 0, 4, 4)
    return mesh(name, parent, vs, fs, mat, p, min(edge, min(size) * 0.445), axis=axis)


def circ(x, y, r, n=48, ang=0):
    return [(x + r * cos(ang + tau * k / n), y + r * sin(ang + tau * k / n)) for k in range(n)]


def rect(x, y, w, h, r=0, n=6, ang=0):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    loop = []
    for k, (dx, dy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        a = dx * (w * 0.5 - r)
        b = dy * (h * 0.5 - r)
        for j in range(n + 1 if r else 1):
            t = (pi / 2) * (k + j / n)
            u = a + r * cos(t)
            v = b + r * sin(t)
            px = x + u * cos(ang) - v * sin(ang)
            py = y + v * cos(ang) + u * sin(ang)
            if not loop or hypot(loop[-1][0] - px, loop[-1][1] - py) > 0.001:
                loop.append((px, py))
    if hypot(loop[-1][0] - loop[0][0], loop[-1][1] - loop[0][1]) < 0.001:
        loop.pop()
    return loop


def stroke(x, y, dx, dy, d):
    return rect(x + dx * 0.5, y + dy * 0.5, hypot(dx, dy) + d, d, d / 2, 4, atan2(dy, dx))


def spin(name, parent, p, profile, mat, n=48, axis="Z", sharp=35, loop=False, edge=0):
    # profile follows the outer meridian from low to high, returning on the inside.
    vs = []
    fs = []
    o = V(p)
    for k, (r, z) in enumerate(profile):
        vs.extend(o + V((x, y, z)) for x, y in circ(0, 0, r, n))
        if k:
            add_ring(fs, (k - 1) * n, k * n, n)
    if loop:
        add_ring(fs, len(vs) - n, 0, n)
    else:
        fs.extend([tuple(reversed(range(n))), tuple(range(len(vs) - n, len(vs)))])
    return mesh(name, parent, vs, fs, mat, p, edge, True, axis, sharp=sharp)


def cyl(name, parent, p, r, h, mat, edge=0.06, n=40, axis="Z"):
    z = h / 2
    e = min(edge, z * 0.95, r * 0.9)
    if e < 0.008:
        prof = [(r, -z), (r, z)]
    else:
        prof = [(r - e + e * cos(t), -z + e + e * sin(t)) for t in (-pi / 2, -pi / 4, 0)]
        prof.extend((r - e + e * cos(t), z - e + e * sin(t)) for t in (0, pi / 4, pi / 2))
    return spin(name, parent, p, prof, mat, n, axis, sharp=52)


def ring(name, parent, p, r, ri, h, mat, edge=0.07, n=48, axis="Z"):
    a = h / 2
    b = min(a * 0.9, (r - ri) * 0.45, edge)
    pr = (
        [(r, -a), (r, a), (ri, a), (ri, -a)]
        if not b
        else [
            (r - b, -a),
            (r, -a + b),
            (r, a - b),
            (r - b, a),
            (ri + b, a),
            (ri, a - b),
            (ri, -a + b),
            (ri + b, -a),
        ]
    )
    return spin(name, parent, p, pr, mat, n, axis, 52, True)


def rod(name, parent, p, q, r, mat, edge=0.05, n=20):
    a, b = V(p), V(q)
    return cyl(name, parent, (a + b) / 2, r, (a - b).length, mat, edge, n, b - a)


def line(name, parent, points, r, mat, smooth=True, closed=False, res=4, section=2):
    p = V(points[0])
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = res
    curve.bevel_depth = r
    curve.bevel_resolution = section
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER" if smooth else "POLY")
    if smooth:
        spline.bezier_points.add(len(points) - 1)
        for v, pt in zip(spline.bezier_points, points):
            v.co = V(pt) - p
            v.handle_left_type = v.handle_right_type = "AUTO"
    else:
        spline.points.add(len(points) - 1)
        for v, pt in zip(spline.points, points):
            v.co = (*(V(pt) - p), 1)
    spline.use_cyclic_u = closed
    curve.materials.append(MATS[mat])
    return create(name, curve, parent, p)


def label(name, parent, p, body, size, mat, axis="Z", angle=0, thick=0.024, align="CENTER"):
    font = bpy.data.curves.new(name, "FONT")
    font.body = body
    font.align_x = align
    font.align_y = "CENTER"
    font.size = size
    font.extrude = thick
    font.resolution_u = 5
    font.space_character = 1.02
    font.materials.append(MATS[mat])
    return create(name, font, parent, p, axisq(axis) @ Quaternion((0, 0, 1), radians(angle)))


def bez(pts, n=10):
    a, b, c, d = map(V, pts)
    return [
        tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u**3 * d)
        for u in [i / n for i in range(n + 1)]
    ]


def path(segs):
    out = [segs[0]]
    for item in segs[1:]:
        if isinstance(item[0], (int, float)):
            out.append(item)
        else:
            out.extend(bez([out[-1], *item[:3]], item[3] if len(item) > 3 else 10)[1:])
    return out


def mirror(half):
    return half + [(-x, y) for x, y in reversed(half) if abs(x) > 0.0001]


def densify(loop, step=1.28):
    pts = []
    for (x, y), (a, b) in zip(loop, loop[1:] + loop[:1]):
        n = max(1, int(hypot(a - x, b - y) / step))
        pts.extend((x + (a - x) * i / n, y + (b - y) * i / n) for i in range(n))
    return pts


def triangulate(loops, step=0, extra=()):
    # Triangulate the complete convex hull. Cross a boundary to toggle the
    # inside bit. This keeps small drilled holes through both skins.
    vs = []
    es = []
    for loop in loops:
        start = len(vs)
        vs.extend(loop)
        es.extend((start + i, start + (i + 1) % len(loop)) for i in range(len(loop)))
    count = len(vs)
    vs.extend(extra)
    if step:
        y0, y1 = min(y for x, y in loops[0]), max(y for x, y in loops[0])
        x0, x1 = min(x for x, y in loops[0]), max(x for x, y in loops[0])
        for j in range(int((y1 - y0) / step)):
            for k in range(int((x1 - x0) / step)):
                vs.append((x0 + (k + 0.224 + 0.5 * (j % 2)) * step, y0 + (0.383 + j) * step))
    pts, edges, faces, orig, oe, _ = geometry.delaunay_2d_cdt([V(p) for p in vs], es, [], 0, 1e-6, True)

    def pair(a, b):
        return (a, b) if a < b else (b, a)

    cut = {pair(*e) for e, q in zip(edges, oe) if q}
    smap = {j: k for k, it in enumerate(orig) for j in it if j < count}
    if len(set(smap.values())) != count or len(cut) != len(es):
        raise ValueError(
            f"Deck with touching or split loops: {len(cut)} vs {len(es)}, unique {len(set(smap.values()))} / {count}"
        )
    adj = defaultdict(list)
    for k, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            adj[pair(a, b)].append(k)
    inside = {}
    stack = []
    for e, q in adj.items():
        if len(q) == 1:
            inside[q[0]] = e in cut
            stack.append(q[0])
    while stack:
        i = stack.pop()
        f = faces[i]
        for a, b in zip(f, f[1:] + f[:1]):
            e = pair(a, b)
            for j in adj[e]:
                if j not in inside:
                    inside[j] = inside[i] ^ (e in cut)
                    stack.append(j)
    tris = [tuple(f) for i, f in enumerate(faces) if inside.get(i)]
    used = {i for f in tris for i in f}
    remap = [smap[k] for k in range(count)]
    remap += sorted(used - set(remap))
    lookup = {v: k for k, v in enumerate(remap)}
    return vs[:count] + [tuple(pts[i]) for i in remap[count:]], [tuple(lookup[v] for v in t) for t in tris]


def sheet(
    name,
    parent,
    outline,
    holes,
    top,
    bot,
    mat,
    edge=0,
    axis="Z",
    smooth=False,
    step=0,
    origin=None,
    side=None,
):
    loops = [outline] + list(holes)
    try:
        points, faces = triangulate(loops, step)
    except ValueError as exc:
        raise ValueError(name + " " + str(exc)) from exc
    vs = [(x, y, a(x, y) if callable(a) else a) for a in (bot, top) for x, y in points]
    n = len(points)
    fs = [f[::-1] for f in faces] + [tuple(i + n for i in f) for f in faces]
    k = 0
    for loop in loops:
        add_ring(fs, k, k + n, len(loop))
        k += len(loop)
    ob = mesh(name, parent, vs, fs, mat, origin, edge, smooth, axis, True, 35 if smooth else None)
    if side:
        ob.data.materials.append(MATS[side])
        for f in ob.data.polygons:
            if len(f.vertices) == 4:
                f.material_index = 1
    return ob


def plate(name, parent, p, w, h, d, r, mat, edge=0.05, n=6, axis="Z", angle=0):
    # Rounded rectangles without triangulated internal faces.
    x, y, z = p
    return loft(
        name,
        parent,
        [(rect(x, y, w, h, r, n, angle), z - d / 2), (rect(x, y, w, h, r, n, angle), z + d / 2)],
        mat,
        edge,
        axis,
        p,
    )


def loft(name, parent, rings, mat, edge=0, axis="Z", origin=None, smooth=True, sharp=35):
    vs = []
    fs = []
    n = len(rings[0][0])
    for k, (loop, z) in enumerate(rings):
        assert len(loop) == n, name
        vs.extend((x, y, z(x, y) if callable(z) else z) for x, y in loop)
        if k:
            add_ring(fs, (k - 1) * n, k * n, n)
    fs.extend([tuple(reversed(range(n))), tuple(range(len(vs) - n, len(vs)))])
    return mesh(name, parent, vs, fs, mat, origin, edge, smooth, axis, True, sharp)


def fillrect(p, w, h, r, th):
    return [rect(*p, w, h, r), rect(*p, w - 2 * th, h - 2 * th, max(0, r - th))]


def bezel(name, parent, p, w, h, r, th, d, mat, edge=0.06):
    x, y, z = p
    a, b = fillrect((x, y), w, h, r, th)
    return sheet(name, parent, a, [b], z + d / 2, z - d / 2, mat, edge)


def ribs(name, parent, p, r, h, count, depth, mat, axis="Z", width=0.35, slant=0):
    vs = []
    fs = []
    for j in range(count):
        k = len(vs)
        for z, off in [(-h / 2, 0), (h / 2, slant)]:
            for rr, u in (
                (r - depth, -width),
                (r + depth, -0.56 * width),
                (r + depth, 0.56 * width),
                (r - depth, width),
            ):
                a = tau * (j + u) / count + off
                vs.append((p[0] + rr * cos(a), p[1] + rr * sin(a), p[2] + z))
        add_ring(fs, k, k + 4, 4)
        fs.extend([(k + 3, k + 2, k + 1, k), (k + 4, k + 5, k + 6, k + 7)])
    return mesh(name, parent, vs, fs, mat, p, axis=axis)


def screw(name, parent, p, r=1.8, axis="Z", mat="Nickel", drive="cross", length=0):
    # The head has a real socket, with a dark bottom in the counterbore.
    q = axisq(axis)
    gp = group(name, p, parent, evidence="mechanical", axis=q)

    def at(d):
        return V(p) + q @ V((0, 0, d))

    spin(
        name + ".head",
        gp,
        p,
        [
            (r * 0.85, -0.08 * r),
            (r, 0.04 * r),
            (r, 0.34 * r),
            (r * 0.95, 0.47 * r),
            (r * 0.73, 0.585 * r),
            (r * 0.52, 0.59 * r),
            (r * 0.43, 0.55 * r),
            (r * 0.43, 0.36 * r),
            (r * 0.43, -0.08 * r),
        ],
        mat,
        24,
        q,
        52,
        True,
    )
    cyl(name + ".socket", gp, at(0.255 * r), r * 0.433, r * 0.22, "Deep", 0, 20, q)
    if drive == "cross":
        vs = []
        fs = []
        for k in range(4):
            loop = (
                [(0.12, 0.12), (0.414, 0.12)]
                + [(0.43 * cos(i * pi / 16), 0.43 * sin(i * pi / 16)) for i in range(2, 7)]
                + [(0.12, 0.414)]
            )
            j = len(vs)
            for z in (0.363, 0.55):
                vs.extend(
                    V(p) + Quaternion((0, 0, 1), pi * k / 2 + 0.28) @ V((x * r, y * r, z * r))
                    for x, y in loop
                )
            n = len(loop)
            add_ring(fs, j, j + n, n)
            fs.extend([tuple(reversed(range(j, j + n))), tuple(range(j + n, j + 2 * n))])
        mesh(name + ".lands", gp, vs, fs, mat, p, axis=q)
    if length:
        cyl(name + ".stem", gp, at(-length / 2), 0.475 * r, length, "Steel", 0.05, 16, q)
    return gp


def ease(x):
    s = max(0.0, min(1.0, x))
    return s * s * (3 - 2 * s)
