"""Round-trip all visible part envelopes and every keyed control through glTF.

Run on the native asset. The GLB importer creates a fresh empty working scene.
A metre-scale Y-up GLB is rotated to Z-up by Blender's built-in importer.
"""

import argparse, json, sys
from pathlib import Path
import bpy
import numpy as np


def assembly(scene):
    def walk(obj):
        if obj.hide_render or obj.hide_viewport:
            return
        yield obj
        for child in obj.children:
            yield from walk(child)

    return {o.name: o for o in walk(scene.objects["T20 • 2023-06"])}


def capture(imported=False):
    sc = bpy.context.scene
    start = 0 if imported else 1
    sc.frame_set(start)
    bpy.context.view_layer.update()
    g = bpy.context.evaluated_depsgraph_get()
    parts = assembly(sc)
    nodes = {}
    boxes = {}
    controls = {}
    for name, obj in parts.items():
        nodes[name] = obj.parent.name if obj.parent else ""
        if obj.type not in ("MESH", "CURVE", "FONT"):
            continue
        evaluated = obj.evaluated_get(g)
        mesh = evaluated.to_mesh()
        try:
            vec = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", vec)
            transform = np.array(evaluated.matrix_world)
            points = vec.reshape((-1, 3)) @ transform[:3, :3].T + transform[:3, 3]
            if imported:
                points = points[:, [0, 2, 1]] * [1000, 1000, -1000]
            boxes[name] = np.stack((points.min(0), points.max(0)))
        finally:
            evaluated.to_mesh_clear()
    moving = [o for o in parts.values() if o.get("axis")]
    for t in range(48):
        sc.frame_set(t + start)
        bpy.context.view_layer.update()
        for obj in moving:
            tr = np.array(obj.matrix_world)
            if imported:
                # The importer changes both parent and child coordinate systems.
                r = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
                tr[:3, 3] = 1000 * r @ tr[:3, 3]
                tr[:3, :3] = r @ tr[:3, :3] @ r.T
            controls.setdefault(obj.name, []).append(tr)
    return nodes, boxes, {k: np.asarray(a) for k, a in controls.items()}


def check(source, destination):
    src, old, motion = capture()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "FINISHED" not in bpy.ops.import_scene.gltf(
        filepath=str(source.resolve()), import_pack_images=False, loglevel=40
    ):
        raise RuntimeError("Reimport failed")
    dst, new, take = capture(True)
    hierarchy = sorted(k for k in set(src) | set(dst) if src.get(k) != dst.get(k))
    aabb = {name: float(np.max(np.abs(old[name] - new[name]))) for name in old.keys() & new.keys()}
    origin = {
        name: float(np.max(np.abs(take[name][:, :3, 3] - motion[name][:, :3, 3])))
        for name in motion.keys() & take.keys()
    }
    axes = {
        name: float(np.max(np.abs(take[name][:, :3, :3] - motion[name][:, :3, :3])))
        for name in motion.keys() & take.keys()
    }
    result = dict(
        nodes=len(src),
        changed_parents=hierarchy,
        rest_bounds_checked=len(aabb),
        unmatched_geometry=sorted(old.keys() ^ new.keys()),
        bounds_max_abs_mm=max(aabb.values()),
        axes=len(axes),
        frames=48,
        unmatched_controls=sorted(motion.keys() ^ take.keys()),
        origin_max_abs_mm=max(origin.values()),
        basis_max_abs=max(axes.values()),
        method="Compare min/max world coordinates of evaluated geometry at rest and control world transforms at all 48 samples. No shader or per-triangle identity claim.",
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n"
    )
    print("Transfer", len(hierarchy), len(aabb), len(axes))
    for metric in [aabb, origin, axes]:
        k = max(metric, key=metric.get)
        print("Max difference", k, metric[k])
    if (
        hierarchy
        or any([result["unmatched_geometry"], result["unmatched_controls"]])
        or len(axes) != 32
        or max(aabb.values()) > 0.005
        or max(origin.values()) > 0.005
        or max(axes.values()) > 0.0001
    ):
        raise RuntimeError("Visual transfer mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    check(opts.source, opts.report)
