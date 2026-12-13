"""Meter-scale glTF 2.0 export of the active assembly and its control take.

Uses evaluated Blender meshes including curves, glyphs and procedural geometry.
Material grain and studio lighting stay in the native project. No external files.
"""

import bpy, numpy as np
import json, struct, argparse, sys
from pathlib import Path

s = bpy.context.scene
s.frame_set(1)
root = s.objects["T20 • 2023-06"]
deps = bpy.context.evaluated_depsgraph_get()
unit = s.unit_settings.scale_length
data = bytearray()
model = {
    "asset": {
        "version": "2.0",
        "generator": "T20-CAD-01 · Blender evaluated assembly",
        "copyright": "2026 zhaozhongyu094-afk | MIT | trademarks excluded",
        "extras": {"license": (Path(__file__).resolve().parents[1] / "LICENSE").read_text(encoding="utf8")},
    },
    "scene": 0,
    "scenes": [{"name": "T20 2023-06", "nodes": [0]}],
    "nodes": [],
    "meshes": [],
    "materials": [],
    "buffers": [],
    "bufferViews": [],
    "accessors": [],
    "animations": [],
}
materials = {}
take = {"name": "Controls | 24 fps", "channels": [], "samplers": []}
joints = []


def accessor(array, tag, component=5126, target=0, bounds=False):
    arr = np.ascontiguousarray(array, dtype={5126: "<f4", 5125: "<u4", 5123: "<u2"}[component])
    while len(data) % 4:
        data.append(0)
    desc = {"buffer": 0, "byteOffset": len(data), "byteLength": arr.nbytes}
    if target:
        desc["target"] = target
    acc = {
        "bufferView": len(model["bufferViews"]),
        "componentType": component,
        "count": int(arr.shape[0]),
        "type": tag,
    }
    if bounds:
        acc["min"] = np.atleast_1d(arr.min(axis=0)).tolist()
        acc["max"] = np.atleast_1d(arr.max(axis=0)).tolist()
    data.extend(arr.tobytes())
    model["bufferViews"].append(desc)
    model["accessors"].append(acc)
    return len(model["accessors"]) - 1


def matindex(mat):
    if mat.name in materials:
        return materials[mat.name]
    rgb = [float(x) for x in mat.diffuse_color]
    out = {
        "name": mat.name,
        "pbrMetallicRoughness": {
            "baseColorFactor": rgb,
            "metallicFactor": float(mat.metallic),
            "roughnessFactor": float(mat.roughness),
        },
    }
    if mat.name in ("Pixel", "Pilot"):
        out["emissiveFactor"] = rgb[:3]
    if mat.name == "Pixel":
        out["doubleSided"] = True
    materials[mat.name] = len(model["materials"])
    model["materials"].append(out)
    return materials[mat.name]


def geometry(obj):
    orig = obj.evaluated_get(deps)
    me = orig.to_mesh(preserve_all_data_layers=False, depsgraph=deps)
    try:
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        if not n:
            return None
        # Deduplicate positions only where the split normals agree.
        pos = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", pos)
        loops = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", loops)
        norms = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", norms)
        tris = np.empty(n * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tris)
        slots = np.empty(n, np.int32)
        me.loop_triangles.foreach_get("material_index", slots)
        p = pos.reshape(-1, 3)[loops] * unit
        norm = norms.reshape(-1, 3)
        lengths = np.linalg.norm(norm, axis=1)
        bad = lengths < 1.0e-6
        norm[bad] = (0, 0, 1)
        norm[~bad] /= lengths[~bad, None]
        table = np.concatenate((p, norm), axis=1)
        if not np.all(np.isfinite(table)):
            raise ValueError(obj.name)
        unique, inv = np.unique(table, axis=0, return_inverse=True)
        remap = inv.reshape(-1)[tris].reshape(-1, 3)
        attrs = {
            "POSITION": accessor(unique[:, :3], "VEC3", target=34962, bounds=True),
            "NORMAL": accessor(unique[:, 3:], "VEC3", target=34962),
        }
        primitives = []
        for i in np.unique(slots):
            idx = remap[slots == i]
            idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
            if not len(idx):
                continue
            prim = {
                "attributes": attrs,
                "indices": accessor(idx.ravel(), "SCALAR", 5123 if len(unique) < 65535 else 5125, 34963),
            }
            if me.materials and me.materials[i]:
                prim["material"] = matindex(me.materials[i])
            primitives.append(prim)
        if not primitives:
            raise ValueError(obj.name + " has no triangles")
        model["meshes"].append({"name": obj.name, "primitives": primitives})
        return len(model["meshes"]) - 1
    finally:
        orig.to_mesh_clear()


def transform(o):
    p, q, scale = o.matrix_local.decompose()
    q.normalize()
    return (list(p * unit), [q.x, q.y, q.z, q.w], list(scale))


def visit(o):
    if o.hide_render or o.hide_viewport:
        return None
    p, q, scale = transform(o)
    node = {"name": o.name, "translation": p, "rotation": q}
    if max(abs(k - 1) for k in scale) > 0.00001:
        node["scale"] = scale
    ix = len(model["nodes"])
    model["nodes"].append(node)
    if o.type in ("MESH", "CURVE", "FONT"):
        m = geometry(o)
        if m is not None:
            node["mesh"] = m
    if o.get("axis"):
        joints.append((ix, o, "translation" if o["axis"].startswith("T") else "rotation"))
    extras = {k: o[k] for k in ("evidence_level", "source_id", "scope", "axis", "board_id") if k in o}
    if extras:
        node["extras"] = extras
    descendants = [visit(c) for c in sorted(o.children, key=lambda x: x.name)]
    if any(d is not None for d in descendants):
        node["children"] = [d for d in descendants if d is not None]
    return ix


def save(dst):
    visit(root)
    timeline = accessor(np.arange(48, dtype=np.float32) / 24.0, "SCALAR", bounds=True)
    keys = {i: [] for i, o, path in joints}
    for frame in range(1, 49):
        s.frame_set(frame)
        for i, o, path in joints:
            p, q, _ = transform(o)
            if path == "rotation" and keys[i] and np.dot(keys[i][-1], q) < 0:
                q = [-v for v in q]
            keys[i].append(p if path == "translation" else q)
    for i, o, path in joints:
        take["channels"].append({"sampler": len(take["samplers"]), "target": {"node": i, "path": path}})
        take["samplers"].append(
            {
                "input": timeline,
                "output": accessor(keys[i], "VEC3" if path == "translation" else "VEC4"),
                "interpolation": "LINEAR",
            }
        )
    model["animations"].append(take)
    while len(data) % 4:
        data.append(0)
    model["buffers"].append({"byteLength": len(data)})
    meta = json.dumps(model, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    meta += b" " * ((-len(meta)) % 4)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, len(meta) + len(data) + 28))
        out.write(struct.pack("<I4s", len(meta), b"JSON"))
        out.write(meta)
        out.write(struct.pack("<I4s", len(data), b"BIN\0"))
        out.write(data)
    print(
        "glTF",
        len(model["nodes"]),
        "nodes",
        len(model["meshes"]),
        "meshes",
        len(joints),
        "tracks",
        dst.stat().st_size,
        "bytes",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    save(ap.parse_args(sys.argv[sys.argv.index("--") + 1 :]).out)
