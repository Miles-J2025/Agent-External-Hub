"""Batch audit of an independently opened T20 project.

The surface test detects transverse triangle intersections. It cannot certify
fits, tolerances, electrical behaviour, or a continuous collision-free path.
"""

import bpy, bmesh, json, argparse, sys, math
from collections import Counter
from pathlib import Path
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

S = bpy.context.scene
S.frame_set(1)
bpy.context.view_layer.update()
objects = {o.name: o for o in S.objects}
root = objects["T20 • 2023-06"]
boards = [o for o in S.objects if o.get("board_id")]
joints = [o for o in S.objects if o.get("axis")]


def belongs(o):
    while o:
        if o == root:
            return True
        o = o.parent
    return False


def mover(o):
    while o:
        if o.get("axis"):
            return o.name
        o = o.parent
    return ""


def box(o):
    pts = [o.matrix_world @ V(x) for x in o.bound_box]
    return (
        tuple(min(x[k] for x in pts) for k in range(3)),
        tuple(max(x[k] for x in pts) for k in range(3)),
    )


def bounds(items):
    boxes = [box(o) for o in items]
    return [round(max(b[1][k] for b in boxes) - min(b[0][k] for b in boxes), 4) for k in range(3)]


def open_hits(pairs):
    g = bpy.context.evaluated_depsgraph_get()
    cache = {}
    extent = {}

    def b(o):
        if o.name not in extent:
            extent[o.name] = box(o.evaluated_get(g))
        return extent[o.name]

    def tree(o):
        if o.name not in cache:
            e = o.evaluated_get(g)
            w = e.matrix_world
            me = e.data
            cache[o.name] = BVHTree.FromPolygons(
                [w @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons]
            )
        return cache[o.name]

    hits = []
    for a, c in pairs:
        low, high = b(a)
        lo, hi = b(c)
        if any(min(high[k], hi[k]) - max(low[k], lo[k]) <= 0.015 for k in range(3)):
            continue
        if tree(a).overlap(tree(c)):
            hits.append([a.name, c.name])
    return hits


def crossings(me):
    """Non-adjacent triangle crossings within one connected component.

    Repeated pins and moulded package details may comprise separate closed
    volumes which meet each other. Do not confuse these with a twisted shell.
    """
    me.calc_loop_triangles()
    tri = [tuple(face.vertices) for face in me.loop_triangles]
    vertices = [v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(vertices, tri, all_triangles=True)
    candidates = [(a, b) for a, b in tree.overlap(tree) if a < b and set(tri[a]).isdisjoint(tri[b])]
    if not candidates:
        return 0
    parent = list(range(len(vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in tri:
        parent[find(a)] = find(b)
        parent[find(c)] = find(b)
    return sum(find(tri[a][0]) == find(tri[b][0]) for a, b in candidates)


def audit():
    members = [o for o in objects.values() if belongs(o)]
    outside = [
        o.name for o in S.objects if not belongs(o) and not o.users_collection[0].name.startswith("9")
    ]
    meshes = [o for o in members if o.type == "MESH"]
    solids = [o for o in meshes if not o.get("open_graphic")]
    issues = []
    report = dict(
        blender=bpy.app.version_string,
        frame=1,
        unit_mm=1000 * S.unit_settings.scale_length,
        model_objects=len(members),
        objects_by_type=dict(Counter(o.type for o in members)),
        collections=len(bpy.data.collections),
        orphan_parts=outside,
        materials=len(bpy.data.materials),
        mount_groups=sum("separation_mm" in o for o in members),
        motion_axes=len(joints),
        mesh_solids=len(solids),
        mesh_graphics=len(meshes) - len(solids),
        base_vertices=sum(len(o.data.vertices) for o in meshes),
        base_faces=sum(len(o.data.polygons) for o in meshes),
        editable_modifiers=sum(len(o.modifiers) for o in members),
        cameras=sum(o.type == "CAMERA" for o in objects.values()),
    )
    for o in solids:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        wrong = sum(1 for e in bm.edges if not e.is_manifold or not e.is_contiguous)
        loose = sum(1 for v in bm.verts if not v.link_edges)
        vol = bm.calc_volume(signed=True)
        if wrong or loose or vol <= 0:
            issues.append([o.name, wrong, loose, round(vol, 6)])
        bm.free()
    report["topology_errors"] = issues
    graph = bpy.context.evaluated_depsgraph_get()
    report["component_crossings"] = {}
    for stage in ("base", "evaluated"):
        results = {}
        for obj in solids:
            data = obj.data if stage == "base" else obj.evaluated_get(graph).data
            count = crossings(data)
            if count:
                results[obj.name] = count
        report["component_crossings"][stage] = results
    report["component_scope"] = (
        "Frame 1, non-adjacent triangles within one connected mesh component. Separate islands in one package excluded."
    )
    report["absolute_file_browser_directories"] = sum(
        1
        for screen in bpy.data.screens
        for area in screen.areas
        for pane in area.spaces
        if pane.type == "FILE_BROWSER"
        and pane.params
        and pane.params.directory
        and not pane.params.directory.startswith(b"//")
    )
    report["scenes"] = sorted(s.name for s in bpy.data.scenes)
    report["external_libraries"] = len(bpy.data.libraries)
    report["unpacked_file_images"] = [
        i.name for i in bpy.data.images if i.source in ("FILE", "SEQUENCE", "MOVIE") and not i.packed_file
    ]
    report["external_fonts"] = [
        f.name for f in bpy.data.fonts if f.filepath not in ("", "<builtin>") and not f.packed_file
    ]
    report["external_dependency_count"] = len(
        [s for s in bpy.utils.blend_paths(absolute=False, packed=False) if s and s != "<builtin>"]
    )
    report["nonfinite"] = [
        o.name for o in members if not all(math.isfinite(v) for r in o.matrix_world for v in r)
    ]
    report["dimension_mm"] = {
        "assembly_XYZ": bounds(o for o in meshes if not o.hide_render),
        "shell_XYZ": bounds([objects["F01.Front tub"], objects["B01.Rear tub"]]),
        "stick_centres": round(
            (
                objects["GL.X | fore aft"].matrix_world.translation
                - objects["GR.X | fore aft"].matrix_world.translation
            ).length,
            4,
        ),
        "nominal_cell_XYZ": bounds(
            [objects["Cell +1.sleeve"], objects["Cell +1.positive"], objects["Cell +1.can"]]
        ),
        "pixel_field_XY": bounds([objects["H04.128 x 64 • sample"]])[:2],
    }
    report["pcb"] = {
        o["board_id"]: dict(
            envelope_mm=[round(float(x), 3) for x in o["footprint_mm"]],
            holes=o["drilled_holes"],
            other_openings=o["openings"],
            source=o["source_id"],
        )
        for o in boards
    }
    report["animation_frames"] = {m.name: m.frame for m in S.timeline_markers}
    active = [o for o in solids if not o.hide_render]
    stocks = [o for o in active if o.name.endswith(".FR4")]
    fixtures = [o for o in active if o not in stocks and not o.name.startswith("W.")]
    report["pcb_surface_pairs"] = open_hits(
        [(o, q) for k, o in enumerate(stocks) for q in fixtures + stocks[:k]]
    )
    drives = {o.name: mover(o) for o in active}
    moving = [o for o in active if drives[o.name]]
    fixed = [o for o in active if not drives[o.name]]
    pairs = [
        (o, q) for k, o in enumerate(moving) for q in fixed + moving[:k] if drives[o.name] != drives[q.name]
    ]
    report["moving_pair_count_per_sample"] = len(pairs)
    report["moving_contacts"] = {}
    report["travel"] = {}
    start = {o.name: o.matrix_basis.copy() for o in joints}
    for t in range(1, 49):
        S.frame_set(t)
        bpy.context.view_layer.update()
        report["moving_contacts"][t] = open_hits(pairs)
        if t != 24:
            continue
        for o in joints:
            x = start[o.name].inverted() @ o.matrix_basis
            disp = (
                x.translation.length if o["axis"].startswith("T") else math.degrees(x.to_quaternion().angle)
            )
            report["travel"][o.name] = round(disp, 4)
    report["nonreturning"] = [
        o.name
        for o in joints
        if any(abs(q - r) > 0.0001 for a, b in zip(start[o.name], o.matrix_basis) for q, r in zip(a, b))
    ]
    for t in (72, 94, 119, 164):
        S.frame_set(t)
        bpy.context.view_layer.update()
        report[f"frame_{t}"] = {
            n: [round(x, 2) for x in objects[n].matrix_world.translation]
            for n in (
                "P • quick panel",
                "B.Case",
                "B36 • slide cover",
                "B41 • cradle",
                "PCB.1.Main | logic",
            )
        }
    S.frame_set(1)
    report["check_scope"] = (
        "Base solids, excluding pixel faces. Evaluated mesh surfaces for boards and keyed controls. 0.015 mm AABB threshold. No cable flex, full containment, tolerance, force or continuous sweep certification."
    )
    errors = []
    if issues or outside or report["nonfinite"] or any(report["component_crossings"].values()):
        errors.append("topology/hierarchy")
    if any(
        report[k]
        for k in (
            "absolute_file_browser_directories",
            "external_libraries",
            "unpacked_file_images",
            "external_fonts",
            "external_dependency_count",
        )
    ):
        errors.append("dependencies")
    if len(boards) != 9 or len(stocks) != 9:
        errors.append("PCB count")
    if (
        len(joints) != 32
        or len(bpy.data.scenes) != 4
        or not report["travel"]
        or min(report["travel"].values()) < 0.05
        or report["nonreturning"]
    ):
        errors.append("motion")
    dim = report["dimension_mm"]
    if abs(dim["shell_XYZ"][0] - 185.0) > 0.8 or abs(dim["stick_centres"] - 104) > 0.2:
        errors.append("scale")
    if report["pcb_surface_pairs"] or any(report["moving_contacts"].values()):
        errors.append("surfaces")
    report["errors"] = errors
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    a.out.parent.mkdir(exist_ok=True, parents=True)
    r = audit()
    a.out.write_text(
        json.dumps(r, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf8", newline="\n"
    )
    print(
        "T20 checks",
        r["errors"],
        "PCB intersections",
        len(r["pcb_surface_pairs"]),
        "motion overlaps",
        sum(map(len, r["moving_contacts"].values())),
    )
    if r["errors"]:
        raise RuntimeError(str(r["errors"]))
