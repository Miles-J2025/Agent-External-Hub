"""Rigid groups in the 48–168 service sequence. Base mesh surface test.

The reference set includes seated sockets and press fits. Only new pair IDs
are compared. Analytical clearances and cable simulation are outside its scope.
"""

import bpy, sys, json, itertools, argparse
from mathutils.bvhtree import BVHTree
from mathutils import Vector as V
from pathlib import Path
from collections import defaultdict

scene = bpy.context.scene


def group(o):
    while o:
        if o.get("separation_mm") is not None:
            return o.name
        o = o.parent
    return "Front"


def box(o):
    pts = [o.matrix_world @ V(x) for x in o.bound_box]
    return tuple(min(p[k] for p in pts) for k in range(3)), tuple(max(p[k] for p in pts) for k in range(3))


def overlap(low, high, g, h, tol=0.045):
    return all(min(high[k], h[k]) - max(low[k], g[k]) > tol for k in range(3))


def sweep(t):
    scene.frame_set(t)
    bpy.context.view_layer.update()
    model = [
        o
        for o in scene.objects
        if o.type == "MESH"
        and not o.hide_render
        and not o.get("open_graphic")
        and not o.name.startswith("Studio")
    ]
    groups = defaultdict(list)
    for obj in model:
        groups[group(obj)].append(obj)
    boxes = {o.name: box(o) for o in model}
    grbox = {
        k: tuple(
            tuple(f(boxes[o.name][i][j] for o in group) for j in range(3)) for i, f in enumerate((min, max))
        )
        for k, group in groups.items()
    }
    cache = {}

    def tree(o):
        if o.name not in cache:
            me = o.data
            w = o.matrix_world
            cache[o.name] = BVHTree.FromPolygons(
                [w @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons]
            )
        return cache[o.name]

    hits = []
    for i, j in itertools.combinations(groups, 2):
        if not overlap(*grbox[i], *grbox[j]):
            continue
        for a in groups[i]:
            if not overlap(*boxes[a.name], *grbox[j]):
                continue
            for b in groups[j]:
                if not overlap(*boxes[a.name], *boxes[b.name]):
                    continue
                if tree(a).overlap(tree(b)):
                    hits.append((i, j, a.name, b.name))
    return hits


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    res = {
        "first": 48,
        "last": 168,
        "frames_checked": 0,
        "reference_contacts": 0,
        "new_contacts": {},
        "landmarks": {},
        "basis": "Different separation groups only. Base mesh triangles. Excludes curves and pixel graphics. 0.045 mm AABB threshold. Seated contacts at 48 retained by name. No swept-volume or tolerance proof.",
    }
    for t in range(48, 169):
        hits = sweep(t)
        if t == 48:
            initial = set(hits)
            res["reference_contacts"] = len(initial)
        new = [x for x in hits if x not in initial]
        res["frames_checked"] += 1
        if t in (48, 72, 94, 119, 164, 168):
            res["landmarks"][t] = len(hits)
        if new:
            res["new_contacts"][t] = new
    scene.frame_set(1)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print("Service sweep", res["frames_checked"], "frames. New contact frames:", list(res["new_contacts"]))
    if res["new_contacts"] or res["landmarks"][164]:
        raise RuntimeError("Inspect the reported service contacts")
