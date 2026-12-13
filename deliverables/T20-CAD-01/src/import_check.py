"""Reopen the GLB with Blender's glTF importer in an empty process."""

import sys, argparse, bpy, json, logging
from mathutils import Vector
from pathlib import Path


def run(source, report):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    logging.disable(logging.INFO)
    status = bpy.ops.import_scene.gltf(
        filepath=str(source.resolve()), import_pack_images=False, loglevel=40
    )
    if "FINISHED" not in status:
        raise RuntimeError("Import failed")
    s = bpy.context.scene
    s.frame_set(0)
    bpy.context.view_layer.update()
    verts = [o.matrix_world @ Vector(v) for o in s.objects if o.type == "MESH" for v in o.bound_box]
    dims = [round(1000 * (max(v[i] for v in verts) - min(v[i] for v in verts)), 3) for i in range(3)]
    j = s.objects["GR.X | fore aft"]
    pos = j.matrix_basis.copy()
    s.frame_set(23)
    q = pos.inverted() @ j.matrix_basis
    data = {
        "importer": bpy.app.version_string,
        "meshes": sum(o.type == "MESH" for o in s.objects),
        "boards": sum(o.name.endswith(".FR4") for o in s.objects),
        "object_count": len(s.objects),
        "actions": len(bpy.data.actions),
        "envelope_mm_import_XYZ": dims,
        "right_pitch_change_rad": round(q.to_quaternion().angle, 6),
    }
    report.parent.mkdir(exist_ok=True, parents=True)
    report.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
    print("Reimport", data)
    if not (
        180 < dims[0] < 192
        and 89 < dims[1] < 103
        and 155 < dims[2] < 168
        and data["boards"] == 9
        and data["right_pitch_change_rad"] > 0.19
    ):
        raise ValueError("Check scale, board meshes or imported action")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--report", type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    run(a.source, a.report)
